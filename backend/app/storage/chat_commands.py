import json
import sqlite3

from app.models.schemas import ModelError
from app.simulation.sessions import SessionContext
from app.storage.commands import fail_command, find_command, finish_command, start_command
from app.storage.database import write_transaction


def stale_revision() -> ModelError:
    return ModelError(409, "stale_revision", "Refresh the session before sending again.")


def claim_chat_command(
    connection: sqlite3.Connection, context: SessionContext, request_id: str,
    request_hash: str, expected_revision: int, *, allow_completed: bool = False,
) -> str | None:
    session = context.session
    with write_transaction(connection):
        previous = find_command(connection, "session", session.id, request_id, request_hash)
        current = connection.execute(
            "SELECT revision, active_branch_id FROM sessions WHERE id = ?", (session.id,)
        ).fetchone()
        if previous is not None:
            result = json.loads(previous)
            view = result.get("view", result)
            proposal = result.get("proposal") or {}
            branch = view.get("active_branch_id", view.get("activeBranchId")) or proposal.get("branch_id", proposal.get("branchId"))
            if current is None or current["active_branch_id"] != context.branch.id or (branch and branch != context.branch.id):
                raise stale_revision()
            return previous
        if (
            current is None
            or expected_revision != session.revision
            or current["revision"] != session.revision
            or current["active_branch_id"] != context.branch.id
        ):
            raise stale_revision()
        if not allow_completed and context.branch.state.status != "active":
            raise ModelError(409, "session_completed", "This session is complete.")

        start_command(connection, "session", session.id, request_id, request_hash)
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
    finish_command(connection, "session", session_id, request_id, result_json)

def fail_chat_command(
    connection: sqlite3.Connection, session_id: str, request_id: str, error: ModelError,
) -> None:
    fail_command(connection, "session", session_id, request_id, error)
