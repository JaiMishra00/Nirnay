import sqlite3
from dataclasses import replace
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from langsmith import tracing_context
from pydantic import StringConstraints

from app.api.sessions import SessionCommandRequest, require_session
from app.cases.schemas import Id, Record, StakeholderReply, StudentMessage
from app.models.schemas import ModelAttempt, ModelError
from app.simulation.activity import read_session_events
from app.simulation.sessions import SessionContext
from app.simulation.views import ChatMessage, StudentView, chat_message, student_view
from app.storage.chat_commands import (
    advance_chat_revision, claim_chat_command, complete_chat_command, fail_chat_command,
)
from app.storage.chat_events import insert_chat_turn
from app.storage.database import connect, write_transaction
from app.workflows.chat import ChatContext, chat_graph


router = APIRouter(prefix="/sessions", tags=["sessions"])


class SendMessageRequest(SessionCommandRequest):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    stakeholder_id: Id | None = None
    discuss: bool = False


class SendMessageResponse(Record):
    messages: list[ChatMessage]
    view: StudentView


@router.post("/{session_id}/messages", response_model_exclude_none=True)
def send_message(
    payload: SendMessageRequest, request: Request, response: Response,
    context: Annotated[SessionContext, Depends(require_session)],
) -> SendMessageResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return _send_message(request, payload, context)
    except ModelError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": str(error)},
            headers={"Cache-Control": "no-store"},
        ) from None


def _send_message(
    request: Request, payload: SendMessageRequest, context: SessionContext,
) -> SendMessageResponse:
    database_path = request.app.state.database_path
    request_id = str(payload.request_id)
    session = context.session
    # Preserve hashes for ordinary sends recorded before discussion mode.
    serialized = payload.model_dump_json(exclude=set() if payload.discuss else {"discuss"})
    request_hash = sha256(f"messages:{serialized}".encode()).hexdigest()
    with connect(database_path) as connection:
        previous = claim_chat_command(connection, context, request_id, request_hash, payload.expected_revision)
    if previous is not None:
        return SendMessageResponse.model_validate_json(previous)

    message = StudentMessage(text=payload.text, stakeholder_id=payload.stakeholder_id)
    graph_context = ChatContext(
        context.case, context.branch.state, context.chat_events, request.app.state.reply_model,
        ModelAttempt(session.id, request_id), request.app.state.settings.model_mode,
    )
    try:
        # Student text and case content must stay out of external LangSmith traces.
        with tracing_context(enabled=False):
            candidate = chat_graph.invoke(
                {"message": message.model_dump(mode="json"), "discuss": payload.discuss}, context=graph_context,
            )
        reply = StakeholderReply.model_validate(candidate["candidate"])
        follow_up = StakeholderReply.model_validate(candidate["follow_up"]) if "follow_up" in candidate else None

        with connect(database_path) as connection, write_transaction(connection):
            advance_chat_revision(connection, context)
            events = insert_chat_turn(connection, context.branch.id, context.branch.state.round_id, message, reply, follow_up)
            updated = replace(
                context,
                session=session.model_copy(update={"revision": session.revision + 1}),
                chat_events=(*context.chat_events, *events),
                activity_events=read_session_events(connection, session.id),
            )
            result = SendMessageResponse(
                messages=[chat_message(context.case, event) for event in events], view=student_view(updated),
            )
            complete_chat_command(connection, session.id, request_id, result.model_dump_json())
        return result
    except ModelError as exc:
        error = exc
    except sqlite3.Error:
        error = ModelError(503, "message_save_failed", "The message could not be saved. Try again.")
    with connect(database_path) as connection:
        fail_chat_command(connection, session.id, request_id, error)
    raise error from None
