import sqlite3
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import StringConstraints

from app.api.sessions import SessionCommandRequest, require_session
from app.cases.schemas import Id, NonnegativeInt, Record
from app.models.schemas import ModelAttempt, ModelError
from app.simulation.activity import read_session_events
from app.simulation.checkpoints import capture_round_checkpoint
from app.simulation.rounds import advance_round, append_decision_events
from app.simulation.sessions import SessionContext
from app.simulation.views import ActionResult, StudentView, student_view
from app.storage.chat_commands import (
    advance_chat_revision, claim_chat_command, complete_chat_command, fail_chat_command,
)
from app.storage.database import connect, write_transaction
from app.storage.decision_commands import complete_interpretation_command, find_proposal_result
from app.storage.repositories import insert_round_checkpoint
from app.workflows.decision import DecisionCandidate, DecisionContext, prepare_decision
from app.workflows.interpret import StrategyMapping, fake_interpreter, interpret_strategy


router = APIRouter(prefix="/sessions", tags=["sessions"])
StrategyText = Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"\S")]


class InterpretStrategyRequest(SessionCommandRequest):
    strategy: StrategyText


class InterpretStrategyResponse(StrategyMapping):
    proposal_id: Id | None = None


class ProposalBinding(Record):
    id: Id
    branch_id: Id
    revision: NonnegativeInt
    round_id: Id
    strategy: StrategyText


class StoredInterpretation(Record):
    mapping: StrategyMapping
    proposal: ProposalBinding | None = None

    def public_response(self) -> InterpretStrategyResponse:
        return InterpretStrategyResponse(
            status=self.mapping.status, option_id=self.mapping.option_id,
            proposal_id=self.proposal.id if self.proposal is not None else None,
        )


class SubmitDecisionRequest(SessionCommandRequest):
    round_id: Id
    option_id: Id
    rationale: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    proposal_id: Id | None = None


class SubmitDecisionResponse(Record):
    outcome: ActionResult
    view: StudentView


@router.post("/{session_id}/interpret", response_model_exclude_none=True)
def interpret(
    payload: InterpretStrategyRequest, request: Request, response: Response,
    context: Annotated[SessionContext, Depends(require_session)],
) -> InterpretStrategyResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return _interpret(payload, request, context)
    except ModelError as error:
        raise _command_http_error(error) from None


@router.post("/{session_id}/decisions", response_model_exclude_none=True)
def submit_decision(
    payload: SubmitDecisionRequest, request: Request, response: Response,
    context: Annotated[SessionContext, Depends(require_session)],
) -> SubmitDecisionResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return _submit_decision(payload, request, context)
    except ModelError as error:
        raise _command_http_error(error) from None


def _command_http_error(error: ModelError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={"code": error.code, "message": str(error)},
        headers={"Cache-Control": "no-store"},
    )


def _interpret(
    payload: InterpretStrategyRequest, request: Request, context: SessionContext,
) -> InterpretStrategyResponse:
    database_path = request.app.state.database_path
    request_id = str(payload.request_id)
    session_id = context.session.id
    request_hash = sha256(f"interpret:{payload.model_dump_json()}".encode()).hexdigest()
    with connect(database_path) as connection:
        previous = claim_chat_command(connection, context, request_id, request_hash, payload.expected_revision)
    if previous is not None:
        return StoredInterpretation.model_validate_json(previous).public_response()

    try:
        interpreter = getattr(request.app.state, "strategy_interpreter", fake_interpreter)
        mapping = interpret_strategy(context, payload.strategy, ModelAttempt(session_id, request_id, operation="interpretation"), interpreter)
        proposal = None
        if mapping.status == "mapped":
            proposal = ProposalBinding(
                id=str(uuid4()), branch_id=context.branch.id, revision=context.session.revision,
                round_id=context.branch.state.round_id, strategy=payload.strategy,
            )
        result = StoredInterpretation(mapping=mapping, proposal=proposal)
        with connect(database_path) as connection:
            complete_interpretation_command(connection, context, request_id, result.model_dump_json())
        return result.public_response()
    except sqlite3.Error:
        error = ModelError(503, "interpretation_save_failed", "The interpretation could not be saved. Try again with a new request.")
    except ModelError as exc:
        error = exc

    with connect(database_path) as connection:
        fail_chat_command(connection, session_id, request_id, error)
    raise error from None


def _submit_decision(
    payload: SubmitDecisionRequest, request: Request, context: SessionContext,
) -> SubmitDecisionResponse:
    database_path = request.app.state.database_path
    request_id = str(payload.request_id)
    session_id = context.session.id
    request_hash = sha256(f"decisions:{payload.model_dump_json()}".encode()).hexdigest()
    with connect(database_path) as connection:
        previous = claim_chat_command(connection, context, request_id, request_hash, payload.expected_revision)
    if previous is not None:
        return SubmitDecisionResponse.model_validate_json(previous)

    try:
        strategy = None
        if payload.proposal_id is not None:
            with connect(database_path) as connection:
                stored = find_proposal_result(connection, session_id, payload.proposal_id)
            strategy = _confirm_proposal(stored, context, payload.option_id)
        candidate = prepare_decision(
            DecisionContext(
                context.case, context.branch.state, ModelAttempt(session_id, request_id, operation="narration"),
                request.app.state.decision_narrator,
            ),
            round_id=payload.round_id, option_id=payload.option_id, rationale=payload.rationale,
        )
        candidate.decision.strategy = strategy
        return _commit_decision(database_path, context, request_id, candidate)
    except sqlite3.Error:
        error = ModelError(503, "decision_commit_failed", "The decision could not be saved. Try again with a new request.")
    except ModelError as exc:
        error = exc

    with connect(database_path) as connection:
        fail_chat_command(connection, session_id, request_id, error)
    raise error from None


def _confirm_proposal(stored: str | None, context: SessionContext, option_id: str) -> str:
    result = StoredInterpretation.model_validate_json(stored) if stored is not None else None
    if result is None or result.proposal is None or result.mapping.status != "mapped":
        raise ModelError(422, "invalid_proposal", "Choose a strategy proposal from this session.")
    proposal = result.proposal
    if (
        proposal.branch_id != context.branch.id
        or proposal.revision != context.session.revision
        or proposal.round_id != context.branch.state.round_id
    ):
        raise ModelError(409, "stale_proposal", "Interpret the strategy again for the current round.")
    if option_id != result.mapping.option_id:
        raise ModelError(422, "proposal_option_mismatch", "Confirm the published option shown in the proposal.")
    return proposal.strategy


def _commit_decision(
    database_path: Path, context: SessionContext, request_id: str, candidate: DecisionCandidate,
) -> SubmitDecisionResponse:
    state = advance_round(context.case, candidate.state)
    branch = context.branch.model_copy(update={"state": state})
    session = context.session
    with connect(database_path) as connection, write_transaction(connection):
        advance_chat_revision(connection, context)
        connection.execute(
            "UPDATE branches SET state_json = ? WHERE id = ? AND session_id = ?",
            (state.model_dump_json(by_alias=True), branch.id, session.id),
        )
        committed, opened = append_decision_events(connection, branch, candidate.state.round_id, candidate.decision)
        checkpoints = context.checkpoints
        if opened is not None:
            checkpoint = capture_round_checkpoint(branch, context.case.id, event_cursor=opened.sequence)
            insert_round_checkpoint(connection, checkpoint)
            checkpoints = (*checkpoints, checkpoint)
        updated = replace(
            context, branch=branch, session=session.model_copy(update={"revision": session.revision + 1}),
            decision_events=(*context.decision_events, committed), checkpoints=checkpoints,
            activity_events=read_session_events(connection, session.id),
        )
        view = student_view(updated)
        result = SubmitDecisionResponse(outcome=view.results[-1], view=view)
        complete_chat_command(connection, session.id, request_id, result.model_dump_json())
    return result
