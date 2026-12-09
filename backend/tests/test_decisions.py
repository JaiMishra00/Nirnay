from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.cases.seed import seed_case
from app.main import create_app
from app.models.schemas import ModelError
from app.simulation.rounds import read_decision_events
from app.simulation.rules import apply_rule_to_copy
from app.storage.database import connect, write_transaction
from app.storage.repositories import get_case_version, list_branch_checkpoints


CASE_ID = "price-of-growth-v1"


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "decisions.sqlite"
    seed_case(path)
    return path


@pytest.fixture
def narrator() -> Mock:
    return Mock(return_value="Protect inspection capacity as the second shift comes online.")


@pytest.fixture
def client(database, narrator, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    with TestClient(create_app(database, decision_narrator=narrator)) as client:
        yield client


def start_room(client: TestClient) -> tuple[str, dict[str, str], dict]:
    response = client.post("/api/sessions", json={"caseVersionId": CASE_ID})
    assert response.status_code == 201
    session = response.json()
    return (
        f"/api/sessions/{session['sessionId']}",
        {"Authorization": f"Bearer {session['accessSecret']}"}, session["view"],
    )


def decision(**changes) -> dict:
    return {
        "requestId": str(uuid4()), "expectedRevision": 0, "roundId": "production-choice",
        "optionId": "add-second-shift", "rationale": "Protect inspection and reduce the wait.", **changes,
    }


def test_both_rounds_restore_and_replay_with_persisted_effects(client, narrator, database):
    path, headers, initial = start_room(client)
    chat = client.post(f"{path}/messages", headers=headers, json={
        "requestId": str(uuid4()), "expectedRevision": 0, "text": "What limits capacity?",
    })
    assert chat.status_code == 200
    assert initial["currentRound"]["options"][0].keys() == {"id", "label", "description"}
    assert "allocation-review" not in {item["id"] for item in initial["releasedEvidence"]}

    first = decision(expectedRevision=1)
    sent = client.post(f"{path}/decisions", headers=headers, json=first)
    assert sent.status_code == 200
    outcome, view = sent.json()["outcome"], sent.json()["view"]
    assert view["revision"] == 2
    assert view["currentRound"]["id"] == "market-response"
    assert view["results"] == [outcome]
    assert outcome["effects"] == ["Capacity +12%", "Waitlist −4 weeks"]
    assert outcome["variableChanges"] == [
        {"variable": "capacityIndex", "before": 100, "after": 112},
        {"variable": "waitlistWeeks", "before": 12, "after": 8},
    ]
    assert {"allocation-review", "dealer-update"} <= {item["id"] for item in view["releasedEvidence"]}
    assert view["chat"] == chat.json()["view"]["chat"]
    narrated_input, attempt = narrator.call_args.args
    assert narrated_input.rationale == first["rationale"]
    assert [change.after for change in narrated_input.variable_changes] == [112, 8]
    assert attempt.request_id == first["requestId"]
    assert outcome["explanation"] == narrator.return_value

    follow_up = client.post(f"{path}/messages", headers=headers, json={
        "requestId": str(uuid4()), "expectedRevision": 2, "text": "What limits capacity?",
    })
    assert follow_up.status_code == 200
    assert follow_up.json()["view"]["results"] == [outcome]
    second = decision(expectedRevision=3, roundId="market-response", optionId="cap-to-verified-output")
    sent_second = client.post(f"{path}/decisions", headers=headers, json=second)
    assert sent_second.status_code == 200
    completed = sent_second.json()["view"]
    assert completed["status"] == "completed"
    assert completed["revision"] == 4
    assert completed["currentRound"]["options"] == []
    assert completed["checkpoints"] == view["checkpoints"]
    assert completed["results"] == [outcome, sent_second.json()["outcome"]]
    assert narrator.call_count == 2

    with TestClient(create_app(database, decision_narrator=narrator)) as restarted:
        assert restarted.get(path, headers=headers).json() == completed
        assert restarted.post(f"{path}/decisions", headers=headers, json=first).json() == sent.json()
        assert restarted.post(f"{path}/decisions", headers=headers, json=second).json() == sent_second.json()
        for blocked, code in [
            ({**second, "rationale": "Changed"}, "request_id_conflict"),
            ({**second, "requestId": str(uuid4()), "expectedRevision": 4}, "session_completed"),
        ]:
            denied = restarted.post(f"{path}/decisions", headers=headers, json=blocked)
            assert denied.status_code == 409
            assert denied.json()["detail"]["code"] == code
    assert narrator.call_count == 2

    branch_id = completed["activeBranchId"]
    with connect(database) as connection:
        case = get_case_version(connection, CASE_ID)
        opening, next_round = list_branch_checkpoints(connection, branch_id)
        events = connection.execute("SELECT type, sequence FROM events ORDER BY sequence").fetchall()
        assert [tuple(event) for event in events] == [
            ("student_message", 1), ("stakeholder_reply", 2), ("decision_committed", 3),
            ("round_opened", 4), ("student_message", 5), ("stakeholder_reply", 6), ("decision_committed", 7),
        ]
        assert next_round.event_cursor == 4
        assert next_round.snapshot.round_id == "market-response"
        assert next_round.snapshot.variables["capacityIndex"] == 112
        assert next_round.snapshot.unlocked_fact_ids == ["allocation-review"]
        for checkpoint, event in zip((opening, next_round), read_decision_events(connection, branch_id), strict=True):
            round_ = next(item for item in case.rounds if item.id == event.round_id)
            option = next(item for item in round_.options if item.id == event.payload.option_id)
            replay = apply_rule_to_copy(case, checkpoint.snapshot, option.rule)
            assert replay.variable_changes == event.payload.variable_changes
            assert replay.newly_unlocked_fact_ids == event.payload.newly_unlocked_fact_ids
            assert event.payload.rationale == first["rationale"]


@pytest.mark.parametrize("failure", ["timeout", "budget", "invalid"])
def test_narration_failure_uses_authored_explanation(client, narrator, database, failure):
    if failure == "timeout":
        narrator.side_effect = TimeoutError
    elif failure == "budget":
        narrator.side_effect = ModelError(429, "budget_exhausted", "Budget exhausted.")
    else:
        narrator.return_value = "  "

    path, headers, _ = start_room(client)
    response = client.post(f"{path}/decisions", headers=headers, json=decision())
    assert response.status_code == 200
    with connect(database) as connection:
        case = get_case_version(connection, CASE_ID)
    assert response.json()["outcome"]["explanation"] == case.rounds[0].options[0].rule.fallback_explanation
    assert response.json()["outcome"]["effects"] == ["Capacity +12%", "Waitlist −4 weeks"]


def test_invalid_submissions_leave_state_unchanged(client, narrator):
    path, headers, original = start_room(client)
    _, foreign_headers, _ = start_room(client)
    assert client.post(f"{path}/decisions", headers=foreign_headers, json=decision()).status_code == 401
    for changes, status, code in [
        ({"expectedRevision": 1}, 409, "stale_revision"),
        ({"roundId": "market-response"}, 409, "round_mismatch"),
        ({"optionId": "cap-to-verified-output"}, 422, "unknown_option"),
        ({"proposalId": "unconfirmed"}, 422, "invalid_proposal"),
    ]:
        denied = client.post(f"{path}/decisions", headers=headers, json=decision(**changes))
        assert denied.status_code == status
        assert denied.json()["detail"]["code"] == code
    assert client.get(path, headers=headers).json() == original
    narrator.assert_not_called()


def test_commit_failure_rolls_back_state_events_and_checkpoint(client, narrator, database):
    path, headers, original = start_room(client)
    payload = decision()
    with connect(database) as connection:
        connection.execute("""
            CREATE TRIGGER fail_decision_commit BEFORE UPDATE OF status ON commands
            WHEN NEW.status = 'succeeded'
            BEGIN SELECT RAISE(ABORT, 'injected failure'); END
        """)

    failed = client.post(f"{path}/decisions", headers=headers, json=payload)
    assert failed.status_code == 503
    assert failed.json()["detail"]["code"] == "decision_commit_failed"
    assert client.get(path, headers=headers).json() == original
    with connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
        assert connection.execute("SELECT status FROM commands").fetchone()[0] == "failed"
        connection.execute("DROP TRIGGER fail_decision_commit")

    assert client.post(f"{path}/decisions", headers=headers, json=payload).json() == failed.json()
    narrator.assert_called_once()
    retried = client.post(f"{path}/decisions", headers=headers, json={**payload, "requestId": str(uuid4())})
    assert retried.status_code == 200
    assert retried.json()["view"]["revision"] == 1


def test_inflight_decision_blocks_duplicate_and_competing_mutation(client, narrator):
    entered = Event()
    release = Event()

    def narrate(*_args):
        entered.set()
        assert release.wait(timeout=10)
        return "Narration"

    narrator.side_effect = narrate
    path, headers, original = start_room(client)
    payload = decision()
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(client.post, f"{path}/decisions", headers=headers, json=payload)
        try:
            assert entered.wait(timeout=10)
            duplicate = client.post(f"{path}/decisions", headers=headers, json=payload)
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"]["code"] == "command_pending"
            assert client.get(path, headers=headers).json() == original
            chat = client.post(f"{path}/messages", headers=headers, json={
                "requestId": str(uuid4()), "expectedRevision": 0, "text": "What limits capacity?",
            })
            assert chat.status_code == 409
            assert chat.json()["detail"]["code"] == "scope_busy"
        finally:
            release.set()
        committed = pending.result(timeout=10)

    assert committed.status_code == 200
    assert client.get(path, headers=headers).json() == committed.json()["view"]
    narrator.assert_called_once()


def strategy(text: str = "  Expand production with a second shift.  ", revision: int = 0) -> dict:
    return {"requestId": str(uuid4()), "expectedRevision": revision, "strategy": text}


def test_mapping_is_replayable_and_commits_only_on_matching_confirmation(client, narrator, database):
    path, headers, original = start_room(client)
    payload = strategy()
    interpreted = client.post(f"{path}/interpret", headers=headers, json=payload)
    assert interpreted.status_code == 200
    proposal = interpreted.json()
    assert proposal.keys() == {"status", "optionId", "proposalId"}
    assert proposal["status"] == "mapped"
    assert proposal["optionId"] == "add-second-shift"
    assert client.get(path, headers=headers).json() == original
    narrator.assert_not_called()
    with connect(database) as connection:
        assert read_decision_events(connection, original["activeBranchId"]) == ()

    with TestClient(create_app(database, decision_narrator=narrator)) as restarted:
        assert restarted.post(f"{path}/interpret", headers=headers, json=payload).json() == proposal
        denied = restarted.post(f"{path}/decisions", headers=headers, json=decision(
            optionId="keep-single-shift", proposalId=proposal["proposalId"],
        ))
        assert denied.status_code == 422
        assert denied.json()["detail"]["code"] == "proposal_option_mismatch"
        assert restarted.get(path, headers=headers).json() == original

        confirmation = decision(optionId=proposal["optionId"], proposalId=proposal["proposalId"])
        confirmed = restarted.post(f"{path}/decisions", headers=headers, json=confirmation)
        assert confirmed.status_code == 200
        assert confirmed.json()["view"]["revision"] == 1
        assert confirmed.json()["view"]["currentRound"]["id"] == "market-response"
        assert restarted.post(f"{path}/decisions", headers=headers, json=confirmation).json() == confirmed.json()
        market_strategy = restarted.post(
            f"{path}/interpret", headers=headers, json=strategy("Cap orders at inspected output.", revision=1),
        )
        assert market_strategy.status_code == 200
        assert market_strategy.json()["optionId"] == "cap-to-verified-output"
        assert restarted.get(path, headers=headers).json() == confirmed.json()["view"]
    narrator.assert_called_once()
    with connect(database) as connection:
        committed, = read_decision_events(connection, original["activeBranchId"])
        assert committed.payload.strategy == payload["strategy"]
        assert committed.payload.rationale == confirmation["rationale"]


@pytest.mark.parametrize(("text", "status"), [
    ("We could run a second shift or stay with one shift.", "ambiguous"),
    ("Build a separate factory overseas.", "unsupported"),
    ("Don't add a second shift.", "unsupported"),
])
def test_unmapped_results_include_only_status(client, text, status):
    path, headers, original = start_room(client)
    response = client.post(f"{path}/interpret", headers=headers, json=strategy(text))
    assert response.status_code == 200
    assert response.json() == {"status": status}
    assert client.get(path, headers=headers).json() == original


@pytest.mark.parametrize("output", [
    {"status": "mapped", "optionId": "fabricated-option"},
    {"status": "mapped", "optionId": "cap-to-verified-output"},
    {"status": "ambiguous", "optionId": "add-second-shift"},
    {"status": "mapped"},
])
def test_invalid_interpreter_output_creates_no_proposal(client, output):
    interpreter = Mock(return_value=output)
    client.app.state.strategy_interpreter = interpreter
    path, headers, original = start_room(client)
    payload = strategy()

    response = client.post(f"{path}/interpret", headers=headers, json=payload)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "invalid_strategy_mapping"
    assert client.post(f"{path}/interpret", headers=headers, json=payload).json() == response.json()
    assert client.get(path, headers=headers).json() == original
    interpreter.assert_called_once()
    input_, attempt = interpreter.call_args.args
    assert input_.strategy == payload["strategy"]
    assert [option.id for option in input_.options] == ["add-second-shift", "keep-single-shift"]
    assert set(input_.options[0].model_dump()) == {"id", "label", "description"}
    assert attempt.request_id == payload["requestId"]


def test_foreign_proposals_and_reused_command_ids_are_rejected(client):
    path, headers, _ = start_room(client)
    other_path, other_headers, other_view = start_room(client)
    payload = strategy()
    assert client.post(f"{path}/interpret", headers=other_headers, json=payload).status_code == 401
    original = client.post(f"{path}/interpret", headers=headers, json=payload).json()
    other = client.post(f"{other_path}/interpret", headers=other_headers, json=payload).json()
    assert original["proposalId"] != other["proposalId"]
    denied = client.post(f"{other_path}/decisions", headers=other_headers, json=decision(
        proposalId=original["proposalId"],
    ))
    assert denied.status_code == 422
    assert denied.json()["detail"]["code"] == "invalid_proposal"
    for route, changed in [
        ("interpret", {**payload, "strategy": "Keep one shift."}),
        ("decisions", decision(requestId=payload["requestId"], proposalId=original["proposalId"])),
    ]:
        conflict = client.post(f"{path}/{route}", headers=headers, json=changed)
        assert conflict.status_code == 409
        assert conflict.json()["detail"]["code"] == "request_id_conflict"
    assert client.get(other_path, headers=other_headers).json() == other_view


@pytest.mark.parametrize("change", ["decision", "revision", "branch"])
def test_proposals_expire_when_the_round_revision_or_branch_changes(client, database, change):
    path, headers, original = start_room(client)
    proposal = client.post(f"{path}/interpret", headers=headers, json=strategy()).json()
    if change == "decision":
        changed = client.post(f"{path}/decisions", headers=headers, json=decision(optionId="keep-single-shift"))
        assert changed.status_code == 200
    elif change == "revision":
        changed = client.post(f"{path}/messages", headers=headers, json={
            "requestId": str(uuid4()), "expectedRevision": 0, "text": "What limits capacity?",
        })
        assert changed.status_code == 200
    else:
        # Model rewind's branch switch directly until the Day 5 route is available.
        # Keep the revision fixed here to verify the branch check independently.
        with connect(database) as connection, write_transaction(connection):
            branch_id = str(uuid4())
            connection.execute(
                "INSERT INTO branches (id, session_id, state_json) SELECT ?, session_id, state_json FROM branches WHERE id = ?",
                (branch_id, original["activeBranchId"]),
            )
            connection.execute("UPDATE sessions SET active_branch_id = ?", (branch_id,))

    current = client.get(path, headers=headers).json()
    rejected = client.post(f"{path}/decisions", headers=headers, json=decision(
        expectedRevision=current["revision"], roundId=current["currentRound"]["id"], proposalId=proposal["proposalId"],
    ))
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "stale_proposal"
    assert client.get(path, headers=headers).json() == current


def test_inflight_interpretation_blocks_competing_decision(client):
    entered = Event()
    release = Event()

    def map_strategy(*_args):
        entered.set()
        assert release.wait(timeout=10)
        return {"status": "mapped", "optionId": "add-second-shift"}

    client.app.state.strategy_interpreter = map_strategy
    path, headers, original = start_room(client)
    payload = strategy()
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(client.post, f"{path}/interpret", headers=headers, json=payload)
        try:
            assert entered.wait(timeout=10)
            duplicate = client.post(f"{path}/interpret", headers=headers, json=payload)
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"]["code"] == "command_pending"
            assert client.get(path, headers=headers).json() == original
            committed = client.post(f"{path}/decisions", headers=headers, json=decision())
            assert committed.status_code == 409
            assert committed.json()["detail"]["code"] == "scope_busy"
        finally:
            release.set()
        interpreted = pending.result(timeout=10)

    assert interpreted.status_code == 200
    assert interpreted.json()["status"] == "mapped"
    assert client.get(path, headers=headers).json() == original
