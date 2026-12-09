from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.cases.seed import seed_case
from app.config import Settings
from app.main import create_app
from app.models.schemas import ModelAttempt, ModelError, ReplyInput
from app.models.usage import SQLiteSpendGuard
from app.storage.commands import start_command
from app.storage.database import connect, initialize_database, write_transaction


INPUT = ReplyInput((("human", "Question"),), ())
REPLY = AIMessage(content="OK", usage_metadata={"input_tokens": 7, "output_tokens": 3, "total_tokens": 10})


def attempt(database, scope, *, operation="stakeholder", scope_type="session"):
    request_id = str(uuid4())
    with connect(database) as connection, write_transaction(connection):
        start_command(connection, scope_type, scope, request_id, request_id)
    return ModelAttempt(scope, request_id, scope_type, operation)


def settings(budget):
    return Settings(
        _env_file=None, model_budget_microusd=budget, model_input_rate=1_000_000,
        model_output_rate=1_000_000, model_provider_input_ceiling=4096, model_input_limit=4096,
    )


def test_guards_shared_budget_and_persists_uncertain_cost_after_restart(tmp_path):
    database = tmp_path / "usage.sqlite"
    initialize_database(database)
    draft = attempt(database, "draft-one", operation="drafting", scope_type="draft")
    session = attempt(database, "session-one")
    guard = SQLiteSpendGuard(database, settings(5000))
    assert guard.invoke(draft, INPUT, 100, lambda: REPLY) == REPLY
    timeout = Mock(side_effect=TimeoutError)
    with pytest.raises(TimeoutError):
        guard.invoke(session, INPUT, 100, timeout)
    timeout.assert_called_once()
    with connect(database) as connection:
        amounts = connection.execute(
            "SELECT operation, status, reserved_microusd, actual_microusd FROM model_usage ORDER BY rowid"
        ).fetchall()
        assert [tuple(row) for row in amounts] == [
            ("drafting", "reconciled", 4196, 10), ("stakeholder", "uncertain", 4196, None),
        ]
        connection.execute("UPDATE model_usage SET status = 'reserved' WHERE operation = 'stakeholder'")

    with TestClient(create_app(database)):
        another = attempt(database, "session-two", operation="interpretation")
        fresh_guard = SQLiteSpendGuard(database, settings(5000))
        provider = Mock(return_value=REPLY)
        with pytest.raises(ModelError, match="budget is exhausted"):
            fresh_guard.invoke(another, INPUT, 100, provider)
        provider.assert_not_called()
        with connect(database) as connection:
            assert connection.execute(
                "SELECT status FROM model_usage WHERE operation = 'stakeholder'"
            ).fetchone()[0] == "uncertain"


def test_global_queue_caps_active_paid_calls(tmp_path):
    database = tmp_path / "usage.sqlite"
    initialize_database(database)
    guard = SQLiteSpendGuard(database, settings(100_000))
    calls = [attempt(database, f"session-{index}") for index in range(4)]
    started = Barrier(4)
    release = Event()

    def call():
        started.wait(timeout=8)
        assert release.wait(timeout=8)
        return REPLY

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(guard.invoke, invocation, INPUT, 100, call) for invocation in calls[:3]]
        try:
            started.wait(timeout=8)
            skipped = Mock(return_value=REPLY)
            with pytest.raises(ModelError) as error:
                guard.invoke(calls[3], INPUT, 100, skipped)
            assert error.value.code == "model_queue_full"
            skipped.assert_not_called()
        finally:
            release.set()
        assert [future.result(timeout=8) for future in futures] == [REPLY] * 3


def test_session_attempts_are_counted_across_commands(tmp_path):
    database = tmp_path / "usage.sqlite"
    initialize_database(database)
    guard = SQLiteSpendGuard(database, settings(100_000))
    for _ in range(12):
        invocation = attempt(database, "one")
        assert guard.invoke(invocation, INPUT, 100, lambda: REPLY) == REPLY
        with connect(database) as connection:
            connection.execute("UPDATE commands SET status = 'succeeded' WHERE request_id = ?", (invocation.request_id,))
    last = attempt(database, "one")
    provider = Mock(return_value=REPLY)
    with pytest.raises(ModelError) as error:
        guard.invoke(last, INPUT, 100, provider)
    assert error.value.code == "session_attempt_limit"
    provider.assert_not_called()


def test_missing_key_keeps_deterministic_student_actions_available(tmp_path, monkeypatch):
    database = tmp_path / "demo.sqlite"
    seed_case(database)
    for key, value in {
        "MODEL_MODE": "openai", "OPENAI_MODEL": "example", "OPENAI_API_KEY": "",
        "MODEL_BUDGET_MICROUSD": "5000", "MODEL_INPUT_RATE": "1", "MODEL_OUTPUT_RATE": "1",
    }.items():
        monkeypatch.setenv(f"DECISION_ROOM_{key}", value)
    with TestClient(create_app(database)) as client:
        session = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
        root = f"/api/sessions/{session['sessionId']}"
        headers = {"Authorization": f"Bearer {session['accessSecret']}"}
        request = {"requestId": str(uuid4()), "expectedRevision": 0, "text": "What limits capacity?"}
        unavailable = client.post(f"{root}/messages", headers=headers, json=request)
        assert unavailable.status_code == 503
        assert unavailable.json()["detail"]["code"] == "provider_unavailable"
        assert client.get(root, headers=headers).json()["chat"] == []
        decision = client.post(f"{root}/decisions", headers=headers, json={
            "requestId": str(uuid4()), "expectedRevision": 0, "rationale": "Reduce excess demand.",
            "roundId": "production-choice", "optionId": "add-second-shift",
        })
        assert decision.status_code == 200
        assert decision.json()["view"]["currentRound"]["id"] == "market-response"
