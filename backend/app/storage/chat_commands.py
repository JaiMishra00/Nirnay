import json
import sqlite3

from app.models.schemas import ModelError
from app.simulation.sessions import SessionContext
from app.storage.database import write_transaction


def stale_revision() -> ModelError:
    return ModelError(409, "stale_revision", "Refresh the session before sending again.")


def claim_chat_command(
    connection: sqlite3.Connection, context: SessionContext, request_id: str,
    request_hash: str, expected_revision: int,
) -> str | None:
    session = context.session
    with write_transaction(connection):
        existing = connection.execute(
            """
            SELECT request_hash, status, result_json, error_json
            FROM commands WHERE scope_type = 'session' AND scope_id = ? AND request_id = ?
            """,
            (session.id, request_id),
        ).fetchone()
        if existing is not None:
            if existing["request_hash"] != request_hash:
                raise ModelError(409, "request_id_conflict", "That request ID was used with a different payload.")
            if existing["status"] == "pending":
                raise ModelError(409, "command_pending", "This request is already in progress.")
            if existing["status"] == "failed":
                raise ModelError(**json.loads(existing["error_json"]))
            return existing["result_json"]

        current = connection.execute(
            "SELECT revision, active_branch_id FROM sessions WHERE id = ?", (session.id,)
        ).fetchone()
        if (
            current is None
            or expected_revision != session.revision
            or current["revision"] != session.revision
            or current["active_branch_id"] != context.branch.id
        ):
            raise stale_revision()
        if context.branch.state.status != "active":
            raise ModelError(409, "session_completed", "This session is complete.")

        connection.execute(
            """
            INSERT INTO commands (scope_type, scope_id, request_id, request_hash, status)
            VALUES ('session', ?, ?, ?, 'pending')
            """,
            (session.id, request_id, request_hash),
        )
    return None


def advance_chat_revision(connection: sqlite3.Connection, context: SessionContext) -> None:
    updated = connection.execute(
        """
        UPDATE sessions SET revision = revision + 1
        WHERE id = ? AND active_branch_id = ? AND revision = ?
        """,
        (context.session.id, context.branch.id, context.session.revision),
    )
    if updated.rowcount != 1:
        raise stale_revision()


def complete_chat_command(
    connection: sqlite3.Connection, session_id: str, request_id: str, result_json: str,
) -> None:
    connection.execute(
        """
        UPDATE commands SET status = 'succeeded', result_json = ?
        WHERE scope_type = 'session' AND scope_id = ? AND request_id = ? AND status = 'pending'
        """,
        (result_json, session_id, request_id),
    )


def fail_chat_command(
    connection: sqlite3.Connection, session_id: str, request_id: str, error: ModelError,
) -> None:
    error_json = json.dumps({
        "status_code": error.status_code, "code": error.code, "message": str(error),
    })
    connection.execute(
        """
        UPDATE commands SET status = 'failed', error_json = ?
        WHERE scope_type = 'session' AND scope_id = ? AND request_id = ? AND status = 'pending'
        """,
        (error_json, session_id, request_id),
    )
