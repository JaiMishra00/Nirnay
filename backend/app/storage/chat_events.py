import json
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import TypeAdapter

from app.cases.schemas import StakeholderReply, StakeholderReplyEvent, StudentMessage, StudentMessageEvent


ChatEvent = StudentMessageEvent | StakeholderReplyEvent
_EVENT = TypeAdapter(ChatEvent)


def read_chat_events(
    connection: sqlite3.Connection, branch_id: str, through: int | None = None,
) -> tuple[ChatEvent, ...]:
    rows = connection.execute(
        """
        SELECT id, branch_id, sequence, round_id, type, payload_json, timestamp
        FROM events WHERE branch_id = ? AND type IN ('student_message', 'stakeholder_reply')
          AND (? IS NULL OR sequence <= ?)
        ORDER BY sequence
        """,
        (branch_id, through, through),
    )
    events = []
    for row in rows:
        fields = dict(row)
        fields["payload"] = json.loads(fields.pop("payload_json"))
        events.append(_EVENT.validate_python(fields))
    return tuple(events)


def insert_chat_turn(
    connection: sqlite3.Connection, branch_id: str, round_id: str,
    message: StudentMessage, reply: StakeholderReply, follow_up: StakeholderReply | None,
) -> tuple[ChatEvent, ...]:
    if not connection.in_transaction:
        raise ValueError("Chat insertion requires a write transaction")
    last_sequence = connection.execute(
        "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE branch_id = ?", (branch_id,)
    ).fetchone()[0]
    fields = {
        "branch_id": branch_id,
        "round_id": round_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    primary_id = str(uuid4())
    events: tuple[ChatEvent, ...] = (
        StudentMessageEvent(
            id=str(uuid4()), sequence=last_sequence + 1, type="student_message", payload=message, **fields
        ),
        StakeholderReplyEvent(
            id=primary_id, sequence=last_sequence + 2, type="stakeholder_reply", payload=reply, **fields
        ),
    )
    if follow_up is not None:
        events = (*events, StakeholderReplyEvent(
            id=str(uuid4()), sequence=last_sequence + 3, type="stakeholder_reply",
            payload=follow_up.model_copy(update={"reply_to_id": primary_id}), **fields,
        ))
    connection.executemany(
        """
        INSERT INTO events (id, branch_id, sequence, round_id, type, payload_json, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                event.id, event.branch_id, event.sequence, event.round_id, event.type,
                event.payload.model_dump_json(by_alias=True), event.timestamp,
            )
            for event in events
        ],
    )
    return events
