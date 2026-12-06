import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from pydantic import ValidationError

from app.cases.schemas import CaseVersion, IncrementEffect
from app.cases.seed import CURATED_FIXTURE, seed_case
from app.storage.database import BUSY_TIMEOUT_MS, connect, write_transaction
from app.storage.repositories import CaseVersionConflict, get_case_version, list_case_versions


@pytest.fixture
def fixture_data() -> dict:
    return json.loads(CURATED_FIXTURE.read_text(encoding="utf-8"))


def test_curated_fixture_round_trip_and_reseed(tmp_path: Path) -> None:
    database = tmp_path / "domain.sqlite"
    expected = CaseVersion.model_validate_json(CURATED_FIXTURE.read_bytes())

    assert seed_case(database) is True
    assert seed_case(database) is False
    with connect(database) as connection:
        assert list_case_versions(connection) == [expected]
        assert get_case_version(connection, expected.id) == expected
        assert get_case_version(connection, "missing") is None
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == BUSY_TIMEOUT_MS

    assert expected.initial_state["capacityIndex"] == 100
    assert expected.initial_state["waitlistWeeks"] == 12
    second_shift = expected.rounds[0].options[0].rule
    increments = [
        (effect.variable, effect.value)
        for effect in second_shift.effects
        if isinstance(effect, IncrementEffect)
    ]
    assert increments == [("capacityIndex", 12), ("waitlistWeeks", -4)]


def test_concurrent_first_seed_keeps_one_version(tmp_path: Path) -> None:
    database = tmp_path / "domain.sqlite"
    start = Barrier(2)

    def seed_together() -> bool:
        start.wait(timeout=5)
        return seed_case(database)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(seed_together)
        second = pool.submit(seed_together)
        assert sorted([first.result(), second.result()]) == [False, True]

    with connect(database) as connection:
        assert len(list_case_versions(connection)) == 1


@pytest.mark.parametrize(
    ("path", "replacement", "message"),
    [
        (("defaultStakeholderId",), "missing", "refer to a stakeholder"),
        (("stakeholders", 0, "id"), "operations", "duplicate stakeholder IDs"),
        (("stakeholders", 0, "evidenceIds", 0), "missing", "must refer to facts"),
        (("facts", 0, "availableFromRound"), "missing", "must refer to a round"),
        (("facts", 0, "source", "page"), 0, "greater than 0"),
        (("rounds", 0, "options", 0, "rule", "effects", 0),
         {"op": "multiply"}, "union_tag_invalid"),
        (("rounds", 0, "options", 0, "rule", "effects", 0),
         {"op": "increment", "variable": "missing", "value": 1}, "declared variable"),
        (("rounds", 0, "options", 0, "rule", "effects", 0),
         {"op": "increment", "variable": "allocationPolicy", "value": 1}, "numeric variable"),
        (("rounds", 0, "options", 0, "rule", "effects", 0),
         {"op": "set", "variable": "capacityIndex", "value": True}, "matching the variable type"),
        (("rounds", 0, "options", 0, "rule", "effects", 0),
         {"op": "unlock_fact", "factId": "missing"}, "must refer to a fact"),
        (("teachingNotes",), "Private", "extra_forbidden"),
    ],
)
def test_invalid_fixture_is_rejected_before_creating_database(
    tmp_path: Path, fixture_data: dict, path: tuple, replacement: object, message: str
) -> None:
    parent = fixture_data
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = replacement

    fixture = tmp_path / "invalid.json"
    fixture.write_text(json.dumps(fixture_data), encoding="utf-8")
    database = tmp_path / "domain.sqlite"

    with pytest.raises(ValidationError, match=message):
        seed_case(database, fixture)
    assert not database.exists()


@pytest.mark.parametrize("edit", [{"title": "Changed"}, {"id": "alternate-id"}])
def test_conflicting_seed_preserves_published_case(
    tmp_path: Path, fixture_data: dict, edit: dict
) -> None:
    database = tmp_path / "domain.sqlite"
    seed_case(database)
    fixture = tmp_path / "conflict.json"
    fixture.write_text(json.dumps(fixture_data | edit), encoding="utf-8")

    with pytest.raises(CaseVersionConflict):
        seed_case(database, fixture)
    with connect(database) as connection:
        assert list_case_versions(connection) == [CaseVersion.model_validate(fixture_data)]


def test_new_version_can_be_inserted_alongside_original(tmp_path: Path, fixture_data: dict) -> None:
    database = tmp_path / "domain.sqlite"
    seed_case(database)
    new_fixture = tmp_path / "v2.json"
    new_fixture.write_text(
        json.dumps(fixture_data | {"id": "price-of-growth-v2", "version": 2}),
        encoding="utf-8",
    )

    assert seed_case(database, new_fixture) is True
    with connect(database) as connection:
        assert [case.version for case in list_case_versions(connection)] == [2, 1]


def test_seed_distinguishes_boolean_and_numeric_state(tmp_path: Path, fixture_data: dict) -> None:
    database = tmp_path / "domain.sqlite"
    fixture = tmp_path / "fixture.json"
    fixture_data["initialState"]["pilotApproved"] = True
    fixture.write_text(json.dumps(fixture_data), encoding="utf-8")
    seed_case(database, fixture)

    fixture_data["initialState"]["pilotApproved"] = 1
    fixture.write_text(json.dumps(fixture_data), encoding="utf-8")
    with pytest.raises(CaseVersionConflict):
        seed_case(database, fixture)


def test_database_guards_immutable_versions_and_branch_ownership(tmp_path: Path) -> None:
    database = tmp_path / "domain.sqlite"
    seed_case(database)

    with connect(database) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute("UPDATE case_versions SET version = 2")
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute("DELETE FROM case_versions")

        insert_session = """
            INSERT INTO sessions (id, secret_hash, case_version_id, active_branch_id, revision)
            VALUES (?, 'test-hash', 'price-of-growth-v1', 'branch-1', 0)
        """
        with write_transaction(connection):
            connection.execute(insert_session, ("session-1",))
            connection.execute(
                "INSERT INTO branches (id, session_id, state_json) VALUES (?, ?, ?)",
                (
                    "branch-1",
                    "session-1",
                    '{"status":"active","roundId":"production-choice","variables":{},"unlockedFactIds":[]}',
                ),
            )

        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            with write_transaction(connection):
                connection.execute(insert_session, ("session-2",))
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
