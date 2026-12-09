import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.sessions import SessionCommandRequest
from app.cases.schemas import BranchState
from app.cases.seed import CURATED_FIXTURE, seed_case
from app.main import create_app
from app.storage.database import connect
from app.storage.repositories import list_branch_checkpoints


CASE_VERSION_ID = "price-of-growth-v1"


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "domain.sqlite"
    seed_case(path)
    return path


@pytest.fixture
def client(database: Path):
    with TestClient(create_app(database)) as client:
        yield client


def start_session(client: TestClient) -> dict:
    response = client.post("/api/sessions", json={"caseVersionId": CASE_VERSION_ID})
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_case_routes_only_return_public_preview_fields(client: TestClient, database: Path) -> None:
    with connect(database) as connection:
        connection.execute(
            """
            INSERT INTO case_drafts (id, revision, status, source_version_id, professor_inputs_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "draft-1", 0, "review", CASE_VERSION_ID,
                json.dumps({"teachingNotes": "private marker"}),
            ),
        )

    listing = client.get("/api/cases")
    assert listing.status_code == 200
    card, = listing.json()
    assert set(card) == {"caseVersionId", "title", "brief"}
    assert card["caseVersionId"] == CASE_VERSION_ID

    preview = client.get(f"/api/cases/{CASE_VERSION_ID}")
    assert preview.status_code == 200
    assert set(preview.json()) == set(card) | {"publicDilemma"}
    assert "private marker" not in preview.text
    assert "dealer-update" not in preview.text

    opened = start_session(client)
    assert "private marker" not in json.dumps(opened["view"])


def test_session_creation_persists_pin_branch_state_and_hash(
    client: TestClient, database: Path
) -> None:
    opened = start_session(client)
    view = opened["view"]
    session_id = opened["sessionId"]
    access_secret = opened["accessSecret"]

    assert set(opened) == {"sessionId", "accessSecret", "view"}
    assert len(access_secret) >= 43
    assert view["sessionId"] == session_id
    assert view["revision"] == 0
    assert view["status"] == "active"
    assert view["caseVersionId"] == CASE_VERSION_ID
    assert view["currentRound"]["id"] == "production-choice"
    assert len(view["stakeholders"]) == 4
    assert all(set(stakeholder) == {"id", "displayName", "role", "archetype"} for stakeholder in view["stakeholders"])
    assert view["stakeholders"][0]["archetype"] == "Cautious CFO"
    assert {fact["id"] for fact in view["releasedEvidence"]} == {
        "production-baseline", "shift-pilot", "client-interviews",
    }
    assert all(
        set(fact) == {"id", "title", "text", "source"} for fact in view["releasedEvidence"]
    )
    assert view["chat"] == view["results"] == []

    with connect(database) as connection:
        row = connection.execute(
            """
            SELECT s.case_version_id, s.secret_hash, s.revision, b.id, b.state_json
            FROM sessions AS s JOIN branches AS b ON b.id = s.active_branch_id
            WHERE s.id = ? AND b.session_id = s.id
            """,
            (session_id,),
        ).fetchone()
        assert row["case_version_id"] == CASE_VERSION_ID
        assert row["secret_hash"] == sha256(access_secret.encode("utf-8")).hexdigest()
        assert row["revision"] == 0
        assert row["id"] == view["activeBranchId"]
        state = BranchState.model_validate_json(row["state_json"])
        assert state.variables == {"capacityIndex": 100, "waitlistWeeks": 12, "allocationPolicy": "standard"}
        assert state.unlocked_fact_ids == []
        checkpoint, = list_branch_checkpoints(connection, row["id"])
        assert checkpoint.branch_id == view["activeBranchId"]
        assert checkpoint.case_version_id == CASE_VERSION_ID
        assert checkpoint.round_id == state.round_id
        assert checkpoint.snapshot == state
        assert checkpoint.event_cursor == 0
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
        assert view["checkpoints"] == [{"id": checkpoint.id, "roundId": state.round_id, "roundTitle": "Production choice"}]


def test_session_get_requires_its_own_bearer_secret(client: TestClient) -> None:
    first = start_session(client)
    second = start_session(client)
    path = f"/api/sessions/{first['sessionId']}"

    for headers in (
        {},
        {"Authorization": "Bearer incorrect"},
        {"Authorization": f"Basic {first['accessSecret']}"},
        {"Authorization": f"Bearer {second['accessSecret']}"},
    ):
        denied = client.get(path, headers=headers)
        assert denied.status_code == 401
        assert denied.headers["www-authenticate"] == "Bearer"
        assert denied.json()["detail"]["code"] == "invalid_session_access"

    headers = {"Authorization": f"Bearer {first['accessSecret']}"}
    missing = client.get("/api/sessions/nonexistent", headers=headers)
    assert missing.status_code == 401
    restored = client.get(path, headers=headers)
    assert restored.status_code == 200
    assert restored.headers["cache-control"] == "no-store"
    assert restored.json() == first["view"]
    assert first["accessSecret"] not in restored.text
    assert first["accessSecret"] != second["accessSecret"]
    assert first["view"]["activeBranchId"] != second["view"]["activeBranchId"]


def test_student_view_applies_round_and_unlock_conditions(client: TestClient, database: Path) -> None:
    opened = start_session(client)
    branch_id = opened["view"]["activeBranchId"]
    path = f"/api/sessions/{opened['sessionId']}"
    headers = {"Authorization": f"Bearer {opened['accessSecret']}"}

    with connect(database) as connection:
        state = BranchState.model_validate_json(
            connection.execute("SELECT state_json FROM branches WHERE id = ?", (branch_id,)).fetchone()[0]
        )
        cases = [
            ("production-choice", ["allocation-review"], set()),
            ("market-response", [], {"dealer-update"}),
            ("market-response", ["allocation-review"], {"dealer-update", "allocation-review"}),
        ]
        for round_id, unlocks, expected_new_facts in cases:
            state.round_id = round_id
            state.unlocked_fact_ids = unlocks
            connection.execute(
                "UPDATE branches SET state_json = ? WHERE id = ?",
                (state.model_dump_json(by_alias=True), branch_id),
            )
            response = client.get(path, headers=headers)
            assert response.status_code == 200
            view = response.json()
            assert view["currentRound"]["id"] == round_id
            assert {fact["id"] for fact in view["releasedEvidence"]} == {
                "production-baseline", "shift-pilot", "client-interviews",
            } | expected_new_facts


def test_session_stays_on_original_case_after_a_new_version_is_seeded(
    client: TestClient, database: Path, tmp_path: Path
) -> None:
    opened = start_session(client)
    sequel = json.loads(CURATED_FIXTURE.read_text(encoding="utf-8")) | {
        "id": "price-of-growth-v2", "version": 2, "title": "Updated case",
    }
    fixture = tmp_path / "v2.json"
    fixture.write_text(json.dumps(sequel), encoding="utf-8")
    seed_case(database, fixture)

    response = client.get(
        f"/api/sessions/{opened['sessionId']}",
        headers={"Authorization": f"Bearer {opened['accessSecret']}"},
    )
    assert response.status_code == 200
    assert response.json() == opened["view"]
    assert client.get("/api/cases/price-of-growth-v2").json()["title"] == "Updated case"


def test_three_sessions_restore_independently_in_a_fresh_app(database: Path) -> None:
    with TestClient(create_app(database)) as client:
        sessions = [start_session(client) for _ in range(3)]

    assert len({session["sessionId"] for session in sessions}) == 3
    assert len({session["accessSecret"] for session in sessions}) == 3
    assert len({session["view"]["activeBranchId"] for session in sessions}) == 3
    assert len({session["view"]["checkpoints"][0]["id"] for session in sessions}) == 3

    changed = sessions[0]
    branch_id = changed["view"]["activeBranchId"]
    with connect(database) as connection:
        opening_checkpoint, = list_branch_checkpoints(connection, branch_id)
        state = opening_checkpoint.snapshot.model_copy(deep=True)
        state.round_id = "market-response"
        state.variables["capacityIndex"] = 112
        connection.execute(
            "UPDATE branches SET state_json = ? WHERE id = ?",
            (state.model_dump_json(by_alias=True), branch_id),
        )
        connection.execute("UPDATE sessions SET revision = 1 WHERE id = ?", (changed["sessionId"],))

    with TestClient(create_app(database)) as restarted:
        for index, session in enumerate(sessions):
            path = f"/api/sessions/{session['sessionId']}"
            other_secret = sessions[(index + 1) % 3]["accessSecret"]
            denied = restarted.get(path, headers={"Authorization": f"Bearer {other_secret}"})
            assert denied.status_code == 401
            headers = {"Authorization": f"Bearer {session['accessSecret']}"}
            response = restarted.get(path, headers=headers)
            assert response.status_code == 200
            restored = response.json()
            assert restarted.get(path, headers=headers).json() == restored
            if index == 0:
                assert restored["revision"] == 1
                assert restored["currentRound"]["id"] == "market-response"
                assert restored["checkpoints"] == changed["view"]["checkpoints"]
            else:
                assert restored == session["view"]

    with connect(database) as connection:
        assert list_branch_checkpoints(connection, branch_id) == (opening_checkpoint,)


def test_authorized_reload_fills_missing_pre_checkpoint_session(
    client: TestClient, database: Path
) -> None:
    opened = start_session(client)
    branch_id = opened["view"]["activeBranchId"]
    path = f"/api/sessions/{opened['sessionId']}"
    with connect(database) as connection:
        connection.execute("DELETE FROM round_checkpoints WHERE branch_id = ?", (branch_id,))

    assert client.get(path, headers={"Authorization": "Bearer invalid"}).status_code == 401
    with connect(database) as connection:
        assert list_branch_checkpoints(connection, branch_id) == ()

    headers = {"Authorization": f"Bearer {opened['accessSecret']}"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.get, path, headers=headers)
        second = pool.submit(client.get, path, headers=headers)
        restored, concurrent_reload = first.result(), second.result()
    assert restored.status_code == concurrent_reload.status_code == 200
    assert restored.json() == concurrent_reload.json()
    checkpoint, = restored.json()["checkpoints"]
    assert checkpoint["roundId"] == "production-choice"
    assert restored.json()["revision"] == 0
    assert client.get(path, headers=headers).json() == restored.json()
    with connect(database) as connection:
        stored, = list_branch_checkpoints(connection, branch_id)
        assert stored.id == checkpoint["id"]
        assert stored.event_cursor == 0


def test_failed_checkpoint_insert_rolls_back_session_and_branch(database: Path) -> None:
    with connect(database) as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_checkpoint BEFORE INSERT ON round_checkpoints
            BEGIN
                SELECT RAISE(ABORT, 'test checkpoint failure');
            END
            """
        )

    with TestClient(create_app(database), raise_server_exceptions=False) as client:
        response = client.post("/api/sessions", json={"caseVersionId": CASE_VERSION_ID})
        assert response.status_code == 500

    with connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM branches").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM round_checkpoints").fetchone()[0] == 0


def test_invalid_start_input_and_missing_versions_leave_database_unchanged(
    client: TestClient, database: Path
) -> None:
    missing_preview = client.get("/api/cases/missing")
    missing_start = client.post("/api/sessions", json={"caseVersionId": "missing"})
    assert missing_preview.status_code == missing_start.status_code == 404
    assert missing_preview.json() == missing_start.json()
    assert client.post("/api/sessions", json={}).status_code == 422

    with connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM branches").fetchone()[0] == 0


def test_future_session_command_inputs_validate_request_id_and_revision() -> None:
    request_id = uuid4()
    payload = SessionCommandRequest.model_validate(
        {"requestId": str(request_id), "expectedRevision": 0}
    )
    assert payload.request_id == request_id
    assert payload.expected_revision == 0
    with pytest.raises(ValidationError):
        SessionCommandRequest.model_validate({"requestId": "invalid", "expectedRevision": -1})
