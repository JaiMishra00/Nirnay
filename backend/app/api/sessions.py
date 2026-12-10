from hmac import compare_digest
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StringConstraints

from app.api.accounts import account_error, current_account
from app.api.cases import case_version_not_found
from app.cases.schemas import Id, NonnegativeInt, Record
from app.simulation.sessions import (
    AssignmentNotFound,
    CaseVersionNotFound,
    InvalidSessionAccess,
    SessionContext,
    create_session,
    load_authorized_session,
)
from app.simulation.views import StudentView, student_view
from app.storage.database import connect, write_transaction


router = APIRouter(prefix="/sessions", tags=["sessions"])
session_bearer = HTTPBearer(auto_error=False)


class StartSessionRequest(Record):
    case_version_id: Id
    assignment_id: Id | None = None


class StartSessionResponse(Record):
    session_id: str
    access_secret: str | None = None
    view: StudentView


class SessionCommandRequest(Record):
    """Common input fields for later commands that change an existing session."""

    request_id: Annotated[UUID, Field(strict=False)]
    expected_revision: NonnegativeInt


def require_session(
    request: Request,
    session_id: str,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(session_bearer)],
) -> SessionContext:
    with connect(request.app.state.database_path) as connection:
        account = current_account(request, connection)
        try:
            return load_authorized_session(connection, session_id, credentials.credentials if credentials else "",
                                           account.id if account else None)
        except InvalidSessionAccess:
            pass
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "invalid_session_access", "message": "Valid session access is required."},
        headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
    )


@router.post("", status_code=status.HTTP_201_CREATED, response_model_exclude_none=True)
def start_session(
    payload: StartSessionRequest, request: Request, response: Response
) -> StartSessionResponse:
    with connect(request.app.state.database_path) as connection:
        try:
            account = current_account(request, connection)
            context, secret = create_session(
                connection, payload.case_version_id, account.id if account else None, payload.assignment_id,
            )
        except AssignmentNotFound:
            raise account_error(404, "assignment_not_found", "This assignment is unavailable for your account.") from None
        except CaseVersionNotFound:
            raise case_version_not_found() from None

    response.headers["Cache-Control"] = "no-store"
    return StartSessionResponse(
        session_id=context.session.id, access_secret=secret, view=student_view(context)
    )


@router.get("/{session_id}", response_model_exclude_none=True)
def get_session(
    response: Response, context: Annotated[SessionContext, Depends(require_session)]
) -> StudentView:
    response.headers["Cache-Control"] = "no-store"
    return student_view(context)


@router.post("/{session_id}/claim", status_code=204)
def claim_session(request: Request, context: Annotated[SessionContext, Depends(require_session)],
                  credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(session_bearer)]) -> None:
    with connect(request.app.state.database_path) as connection, write_transaction(connection):
        account = current_account(request, connection)
        if account is None:
            raise account_error(401, "login_required", "Sign in to save this simulation to your account.")
        owner = connection.execute("SELECT account_id FROM session_owners WHERE session_id = ?", (context.session.id,)).fetchone()
        if owner and owner["account_id"] == account.id:
            return
        if owner or not credentials or not compare_digest(context.session.secret_hash, sha256(credentials.credentials.encode()).hexdigest()):
            raise account_error(403, "claim_denied", "This simulation could not be linked to your account.")
        connection.execute("INSERT INTO session_owners (session_id, account_id) VALUES (?, ?)",
                           (context.session.id, account.id))


class Notes(Record):
    text: Annotated[str, StringConstraints(max_length=12000)] = ""
    revision: NonnegativeInt = 0


@router.get("/{session_id}/notes")
def get_notes(request: Request, response: Response, context: Annotated[SessionContext, Depends(require_session)]) -> Notes:
    response.headers["Cache-Control"] = "no-store"
    with connect(request.app.state.database_path) as connection:
        row = connection.execute("SELECT text, revision FROM session_notes WHERE session_id = ?", (context.session.id,)).fetchone()
    return Notes.model_validate(dict(row)) if row else Notes()


@router.put("/{session_id}/notes")
def save_notes(payload: Notes, request: Request, response: Response,
               context: Annotated[SessionContext, Depends(require_session)]) -> Notes:
    response.headers["Cache-Control"] = "no-store"
    with connect(request.app.state.database_path) as connection, write_transaction(connection):
        row = connection.execute("SELECT text, revision FROM session_notes WHERE session_id = ?", (context.session.id,)).fetchone()
        if row and row["text"] == payload.text:
            return Notes.model_validate(dict(row))
        if (row["revision"] if row else 0) != payload.revision:
            raise account_error(409, "notes_changed", "Notes changed in another tab. Reload to see the saved version.")
        result = Notes(text=payload.text, revision=payload.revision + 1)
        connection.execute("""INSERT INTO session_notes (session_id, text, revision) VALUES (?, ?, ?)
                              ON CONFLICT(session_id) DO UPDATE SET text = excluded.text, revision = excluded.revision""",
                           (context.session.id, result.text, result.revision))
    return result
