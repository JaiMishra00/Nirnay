from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field

from app.api.cases import case_version_not_found
from app.cases.schemas import Id, NonnegativeInt, Record
from app.simulation.sessions import (
    CaseVersionNotFound,
    InvalidSessionAccess,
    SessionContext,
    create_session,
    load_authorized_session,
)
from app.simulation.views import StudentView, student_view
from app.storage.database import connect


router = APIRouter(prefix="/sessions", tags=["sessions"])
session_bearer = HTTPBearer(auto_error=False)


class StartSessionRequest(Record):
    case_version_id: Id


class StartSessionResponse(Record):
    session_id: str
    access_secret: str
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
    if credentials is not None:
        with connect(request.app.state.database_path) as connection:
            try:
                return load_authorized_session(connection, session_id, credentials.credentials)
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
            context, secret = create_session(connection, payload.case_version_id)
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
