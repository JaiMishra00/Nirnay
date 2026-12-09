import sqlite3

from app.cases.schemas import Branch, DecisionCommittedEvent, RoundCheckpoint
from app.simulation.rounds import read_decision_events
from app.storage.chat_events import ChatEvent, read_chat_events
from app.storage.repositories import list_branch_checkpoints


def read_lineage(
    connection: sqlite3.Connection, branch: Branch, case_version_id: str,
) -> tuple[tuple[RoundCheckpoint, ...], tuple[ChatEvent, ...], tuple[DecisionCommittedEvent, ...]]:
    """Read ancestor segments through their fork cursor, followed by the active branch."""
    segments = [(branch.id, None)]
    parent_id = branch.parent_checkpoint_id
    seen = {branch.id}
    while parent_id is not None:
        parent = connection.execute(
            """
            SELECT c.branch_id, c.event_cursor, b.parent_checkpoint_id
            FROM round_checkpoints AS c JOIN branches AS b ON b.id = c.branch_id
            WHERE c.id = ? AND b.session_id = ? AND c.case_version_id = ?
            """,
            (parent_id, branch.session_id, case_version_id),
        ).fetchone()
        if parent is None or parent["branch_id"] in seen:
            raise RuntimeError("Invalid session branch lineage")
        seen.add(parent["branch_id"])
        segments.append((parent["branch_id"], parent["event_cursor"]))
        parent_id = parent["parent_checkpoint_id"]

    checkpoints: list[RoundCheckpoint] = []
    chat = []
    decisions = []
    for branch_id, through in reversed(segments):
        checkpoints.extend(
            checkpoint for checkpoint in list_branch_checkpoints(connection, branch_id)
            if checkpoint.case_version_id == case_version_id
            and (through is None or checkpoint.event_cursor <= through)
        )
        chat.extend(read_chat_events(connection, branch_id, through))
        decisions.extend(read_decision_events(connection, branch_id, through))
    return tuple(checkpoints), tuple(chat), tuple(decisions)
