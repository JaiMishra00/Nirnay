from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, status

from app.simulation.views import CaseCard, CasePreview, case_card, case_preview
from app.storage.database import connect
from app.storage.repositories import get_case_version, list_case_versions


router = APIRouter(prefix="/cases", tags=["cases"])


def case_version_not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "case_version_not_found", "message": "Published case version not found."},
    )


@router.get("")
def list_cases(request: Request) -> list[CaseCard]:
    with connect(request.app.state.database_path) as connection:
        return [case_card(case) for case in list_case_versions(connection)]


@router.get("/{versionId}")
def get_case_preview(
    request: Request, version_id: Annotated[str, Path(alias="versionId")]
) -> CasePreview:
    with connect(request.app.state.database_path) as connection:
        case = get_case_version(connection, version_id)
    if case is None:
        raise case_version_not_found()
    return case_preview(case)
