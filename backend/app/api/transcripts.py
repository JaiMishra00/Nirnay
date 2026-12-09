from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.api.sessions import require_session
from app.simulation.sessions import SessionContext
from app.simulation.transcript import build_transcript


router = APIRouter(prefix="/sessions", tags=["sessions"])


class MarkdownResponse(Response):
    media_type = "text/markdown"


@router.get("/{session_id}/transcript", response_class=MarkdownResponse)
def download_transcript(context: Annotated[SessionContext, Depends(require_session)]) -> MarkdownResponse:
    if context.branch.state.status != "completed":
        raise HTTPException(
            status_code=409,
            detail={"code": "session_incomplete", "message": "Complete the case before downloading a transcript."},
            headers={"Cache-Control": "no-store"},
        )
    return MarkdownResponse(
        build_transcript(context),
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="decision-room-transcript.md"',
        },
    )
