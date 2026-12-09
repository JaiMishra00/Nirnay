import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.cases.schemas import (
    Branch, BranchState, CaseVersion, DecisionCommitted, DecisionCommittedEvent, RoundOpenedEvent,
)


def advance_round(case: CaseVersion, state: BranchState) -> BranchState:
    current = next(index for index, round_ in enumerate(case.rounds) if round_.id == state.round_id)
    if current + 1 == len(case.rounds):
        return state.model_copy(update={"status": "completed"})
    return state.model_copy(update={"round_id": case.rounds[current + 1].id})


def read_decision_events(
    connection: sqlite3.Connection, branch_id: str, through: int | None = None,
) -> tuple[DecisionCommittedEvent, ...]:
    rows = connection.execute(
        """
        SELECT id, branch_id, sequence, round_id, payload_json, timestamp
        FROM events WHERE branch_id = ? AND type = 'decision_committed'
          AND (? IS NULL OR sequence <= ?)
        ORDER BY sequence
        """,
        (branch_id, through, through),
    )
    events = []
    for row in rows:
        fields = dict(row)
        payload = DecisionCommitted.model_validate_json(fields.pop("payload_json"))
        events.append(DecisionCommittedEvent(type="decision_committed", payload=payload, **fields))
    return tuple(events)


def append_decision_events(
    connection: sqlite3.Connection, branch: Branch, previous_round_id: str, decision: DecisionCommitted,
) -> tuple[DecisionCommittedEvent, RoundOpenedEvent | None]:
    if not connection.in_transaction:
        raise ValueError("Decision insertion requires a write transaction")
    sequence = connection.execute(
        "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE branch_id = ?", (branch.id,)
    ).fetchone()[0] + 1
    timestamp = datetime.now(timezone.utc).isoformat()
    committed = DecisionCommittedEvent(
        id=str(uuid4()), branch_id=branch.id, sequence=sequence, round_id=previous_round_id,
        type="decision_committed", payload=decision, timestamp=timestamp,
    )
    _insert_event(connection, committed, decision.model_dump_json(by_alias=True, exclude_none=True))

    opened = None
    if branch.state.status == "active":
        opened = RoundOpenedEvent(
            id=str(uuid4()), branch_id=branch.id, sequence=sequence + 1, round_id=branch.state.round_id,
            type="round_opened", timestamp=timestamp,
        )
        _insert_event(connection, opened, "null")
    return committed, opened


def _insert_event(
    connection: sqlite3.Connection, event: DecisionCommittedEvent | RoundOpenedEvent, payload_json: str,
) -> None:
    connection.execute(
        """
        INSERT INTO events (id, branch_id, sequence, round_id, type, payload_json, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (event.id, event.branch_id, event.sequence, event.round_id, event.type, payload_json, event.timestamp),
    )
