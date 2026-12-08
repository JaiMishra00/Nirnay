import sqlite3

from app.simulation.sessions import SessionContext
from app.storage.chat_commands import complete_chat_command, stale_revision
from app.storage.database import write_transaction


def complete_interpretation_command(
    connection: sqlite3.Connection, context: SessionContext, request_id: str, result_json: str,
) -> None:
    # Check the original snapshot again after the interpreter has returned, without advancing it.
    with write_transaction(connection):
        current = connection.execute(
            "SELECT 1 FROM sessions WHERE id = ? AND active_branch_id = ? AND revision = ?",
            (context.session.id, context.branch.id, context.session.revision),
        ).fetchone()
        if current is None:
            raise stale_revision()
        complete_chat_command(connection, context.session.id, request_id, result_json)


def find_proposal_result(connection: sqlite3.Connection, session_id: str, proposal_id: str) -> str | None:
    row = connection.execute(
        """
        SELECT result_json FROM commands
        WHERE scope_type = 'session' AND scope_id = ? AND status = 'succeeded'
            AND json_extract(result_json, '$.proposal.id') = ?
        """,
        (session_id, proposal_id),
    ).fetchone()
    return row["result_json"] if row is not None else None
