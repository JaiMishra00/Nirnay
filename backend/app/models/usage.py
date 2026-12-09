from collections.abc import Callable
from pathlib import Path
from threading import BoundedSemaphore
from uuid import uuid4

from langchain_core.messages import AIMessage

from app.config import Settings
from app.models.schemas import ModelAttempt, ModelError, ReplyInput
from app.storage.database import connect, write_transaction


def _cost(tokens: int, rate: int) -> int:
    return (tokens * rate + 999_999) // 1_000_000


class SQLiteSpendGuard:
    def __init__(self, database: Path, settings: Settings):
        if not all((settings.model_budget_microusd, settings.model_input_rate, settings.model_output_rate)):
            raise RuntimeError("Hosted model mode requires an enforced spend guard and configured positive token rates.")
        self.database = database
        self.settings = settings
        self.slots = BoundedSemaphore(3)

    def invoke(
        self, attempt: ModelAttempt, input_: ReplyInput, max_output_tokens: int,
        call: Callable[[], AIMessage],
    ) -> AIMessage:
        # The configured input ceiling must cover the provider model's maximum accepted prompt.
        # The byte check bounds local input; the reservation uses the full configured ceiling.
        size = 2048 + sum(len(role.encode()) + len(text.encode()) + 32 for role, text in input_.messages)
        if size > min(self.settings.model_input_limit, self.settings.model_provider_input_ceiling):
            raise ModelError(422, "model_input_too_large", "Shorten the material before sending it to the model.")
        if not self.slots.acquire(timeout=2):
            raise ModelError(503, "model_queue_full", "The model is busy. Try again shortly.")

        try:
            reservation = self._reserve(attempt, max_output_tokens)
            try:
                reply = call()
            except BaseException:
                self._reconcile(reservation, None)
                raise
            self._reconcile(reservation, reply)
            return reply
        finally:
            self.slots.release()

    def _reserve(self, attempt: ModelAttempt, max_output: int) -> str:
        settings = self.settings
        maximum = _cost(settings.model_provider_input_ceiling, settings.model_input_rate) + _cost(
            max_output, settings.model_output_rate,
        )
        with connect(self.database) as connection, write_transaction(connection):
            spent = connection.execute(
                """SELECT COALESCE(SUM(CASE WHEN status = 'reconciled' THEN actual_microusd
                                            ELSE reserved_microusd END), 0)
                   FROM model_usage WHERE status <> 'released'""",
            ).fetchone()[0]
            if spent + maximum > settings.model_budget_microusd:
                raise ModelError(429, "budget_exhausted", "The demo model budget is exhausted.")
            if attempt.scope_type == "session" and attempt.operation == "stakeholder":
                attempts = connection.execute(
                    """SELECT COUNT(*) FROM model_usage
                       WHERE scope_type = 'session' AND scope_id = ? AND operation = 'stakeholder'""",
                    (attempt.session_id,),
                ).fetchone()[0]
                if attempts >= 12:
                    raise ModelError(429, "session_attempt_limit", "This session has used its 12 stakeholder model attempts.")
            reservation = str(uuid4())
            connection.execute(
                """INSERT INTO model_usage
                   (id, scope_type, scope_id, request_id, operation, status, reserved_microusd)
                   VALUES (?, ?, ?, ?, ?, 'reserved', ?)""",
                (reservation, attempt.scope_type, attempt.session_id, attempt.request_id, attempt.operation, maximum),
            )
            return reservation

    def _reconcile(self, reservation: str, reply: AIMessage | None) -> None:
        usage = reply.usage_metadata if reply is not None else None
        with connect(self.database) as connection, write_transaction(connection):
            if usage is None:
                connection.execute("UPDATE model_usage SET status = 'uncertain' WHERE id = ?", (reservation,))
                return
            input_tokens, output_tokens = usage["input_tokens"], usage["output_tokens"]
            actual = _cost(input_tokens, self.settings.model_input_rate) + _cost(
                output_tokens, self.settings.model_output_rate,
            )
            connection.execute(
                """UPDATE model_usage SET status = 'reconciled', actual_microusd = ?, input_tokens = ?,
                   output_tokens = ? WHERE id = ?""",
                (actual, input_tokens, output_tokens, reservation),
            )
