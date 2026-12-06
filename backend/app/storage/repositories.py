import json
import sqlite3

from app.cases.schemas import BranchState, CaseVersion, RoundCheckpoint


class CaseVersionConflict(ValueError):
    """A published ID or version number already identifies different content."""


def insert_case_version(connection: sqlite3.Connection, case: CaseVersion) -> bool:
    """Insert a validated seed version. Return False for an identical retry."""
    if not connection.in_transaction:
        raise ValueError("Case version insertion requires a write transaction")

    content = _case_json(case)
    cursor = connection.execute(
        """
        INSERT INTO case_versions (id, case_id, version, schema_version, content_json)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        (case.id, case.case_id, case.version, case.schema_version, content),
    )
    if cursor.rowcount == 1:
        return True

    existing = get_case_version(connection, case.id)
    if existing is not None and _case_json(existing) == content:
        return False
    raise CaseVersionConflict("Published case version conflicts with an existing record")


def get_case_version(connection: sqlite3.Connection, version_id: str) -> CaseVersion | None:
    row = connection.execute(
        "SELECT content_json FROM case_versions WHERE id = ?", (version_id,)
    ).fetchone()
    if row is None:
        return None
    return CaseVersion.model_validate_json(row["content_json"])


def list_case_versions(connection: sqlite3.Connection) -> list[CaseVersion]:
    rows = connection.execute(
        "SELECT content_json FROM case_versions ORDER BY case_id, version DESC"
    )
    return [CaseVersion.model_validate_json(row["content_json"]) for row in rows]


def insert_round_checkpoint(
    connection: sqlite3.Connection, checkpoint: RoundCheckpoint
) -> None:
    if not connection.in_transaction:
        raise ValueError("Round checkpoint insertion requires a write transaction")

    connection.execute(
        """
        INSERT INTO round_checkpoints
            (id, branch_id, case_version_id, round_id, snapshot_json, event_cursor)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            checkpoint.id,
            checkpoint.branch_id,
            checkpoint.case_version_id,
            checkpoint.round_id,
            checkpoint.snapshot.model_dump_json(by_alias=True),
            checkpoint.event_cursor,
        ),
    )


def list_branch_checkpoints(
    connection: sqlite3.Connection, branch_id: str
) -> tuple[RoundCheckpoint, ...]:
    rows = connection.execute(
        """
        SELECT id, branch_id, case_version_id, round_id, snapshot_json, event_cursor
        FROM round_checkpoints
        WHERE branch_id = ?
        ORDER BY event_cursor, id
        """,
        (branch_id,),
    )
    return tuple(
        RoundCheckpoint(
            id=row["id"],
            branch_id=row["branch_id"],
            case_version_id=row["case_version_id"],
            round_id=row["round_id"],
            snapshot=BranchState.model_validate_json(row["snapshot_json"]),
            event_cursor=row["event_cursor"],
        )
        for row in rows
    )


def _case_json(case: CaseVersion) -> str:
    # JSON comparison ignores object key order and distinguishes true from 1.
    return json.dumps(case.model_dump(mode="json", by_alias=True), sort_keys=True)
