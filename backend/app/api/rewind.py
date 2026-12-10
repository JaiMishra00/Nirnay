import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response

from app.api.decisions import _command_http_error
from app.api.sessions import SessionCommandRequest, require_session
from app.cases.schemas import Branch, Id
from app.models.schemas import ModelError
from app.simulation.activity import read_session_events
from app.simulation.branches import read_lineage
from app.simulation.sessions import SessionContext
from app.simulation.views import StudentView, student_view
from app.storage.chat_commands import (
    advance_chat_revision, claim_chat_command, complete_chat_command, fail_chat_command,
)
from app.storage.database import connect, write_transaction


router = APIRouter(prefix="/sessions", tags=["sessions"])


class RewindRequest(SessionCommandRequest):
    checkpoint_id: Id


@router.post("/{session_id}/rewind", response_model_exclude_none=True)
def rewind(
    payload: RewindRequest, request: Request, response: Response,
    context: Annotated[SessionContext, Depends(require_session)],
) -> StudentView:
    response.headers["Cache-Control"] = "no-store"
    with connect(request.app.state.database_path) as connection:
        request_id = str(payload.request_id)
        request_hash = sha256(f"rewind:{payload.model_dump_json()}".encode()).hexdigest()
        try:
            previous = claim_chat_command(
                connection, context, request_id, request_hash, payload.expected_revision, allow_completed=True,
            )
        except ModelError as error:
            raise _command_http_error(error) from None
        if previous is not None:
            return StudentView.model_validate_json(previous)

        try:
            return _rewind(connection, context, request_id, payload.checkpoint_id)
        except ModelError as exc:
            error = exc
        except sqlite3.Error:
            error = ModelError(503, "rewind_failed", "Rewind could not be saved. Try again.")
        fail_chat_command(connection, context.session.id, request_id, error)
        raise _command_http_error(error) from None


def _rewind(
    connection: sqlite3.Connection, context: SessionContext, request_id: str, checkpoint_id: str,
) -> StudentView:
    checkpoint = next((item for item in context.checkpoints if item.id == checkpoint_id), None)
    if checkpoint is None:
        raise ModelError(422, "invalid_checkpoint", "Choose a round opening from the current timeline.")

    branch = Branch(
        id=str(uuid4()), session_id=context.session.id,
        parent_checkpoint_id=checkpoint.id, state=checkpoint.snapshot,
    )
    timestamp = datetime.now(timezone.utc).isoformat()
    with write_transaction(connection):
        advance_chat_revision(connection, context)
        connection.execute(
            "INSERT INTO branches (id, session_id, parent_checkpoint_id, state_json) VALUES (?, ?, ?, ?)",
            (branch.id, branch.session_id, branch.parent_checkpoint_id, branch.state.model_dump_json(by_alias=True)),
        )
        connection.execute(
            "UPDATE sessions SET active_branch_id = ? WHERE id = ?", (branch.id, branch.session_id),
        )
        connection.execute("INSERT INTO rewind_events VALUES (?, ?, ?)", (branch.id, context.branch.id, timestamp))
        checkpoints, chat, decisions = read_lineage(connection, branch, context.case.id)
        session = context.session.model_copy(
            update={"active_branch_id": branch.id, "revision": context.session.revision + 1},
        )
        view = student_view(replace(
            context, session=session, branch=branch, checkpoints=checkpoints,
            chat_events=chat, decision_events=decisions,
            activity_events=read_session_events(connection, session.id),
            rewinds=(*context.rewinds, (timestamp, checkpoint.round_id)),
        ))
        complete_chat_command(connection, session.id, request_id, view.model_dump_json())
    return view
