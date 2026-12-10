import json
import sqlite3
from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import Field, JsonValue, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.decisions import _command_http_error
from app.cases.archetypes import STAKEHOLDER_TEMPLATES
from app.cases.drafts import (
    InvalidCandidate, create_draft, get_draft, save_candidate, validate_candidate, validate_professor_inputs,
)
from app.cases.pdf_parser import MAX_PDF_BYTES, extract_pdf_pages
from app.cases.schemas import CaseDraft, NonnegativeInt, ProfessorInputs, Record
from app.models.schemas import ModelAttempt, ModelError
from app.simulation.views import CasePreview, case_preview
from app.storage.commands import fail_command, find_command, finish_command, start_command
from app.storage.database import connect, write_transaction
from app.storage.repositories import get_case_version
from app.workflows.studio import StudioContext, run_studio


router = APIRouter(prefix="/drafts", tags=["case studio"])


class DraftCommand(Record):
    request_id: Annotated[UUID, Field(strict=False)]
    expected_revision: NonnegativeInt


class EditDraft(DraftCommand):
    candidate: dict[str, JsonValue]
    teaching_notes: str
    learning_objectives: list[str]
    dilemma: str


def _draft_error(error: ModelError) -> HTTPException:
    if isinstance(error, InvalidCandidate):
        return HTTPException(
            error.status_code, {"code": error.code, "message": str(error), "fields": error.errors},
            headers={"Cache-Control": "no-store"},
        )
    return _command_http_error(error)


@router.post("", status_code=201)
async def create(
    request: Request,
    request_id: Annotated[UUID, Form(alias="requestId")],
    pdf: Annotated[UploadFile | None, File()] = None,
    source_version_id: Annotated[str | None, Form(alias="sourceVersionId")] = None,
    teaching_notes: Annotated[str, Form(alias="teachingNotes", max_length=15000)] = "",
    learning_objectives: Annotated[str, Form(alias="learningObjectives", max_length=5000)] = "",
    dilemma: Annotated[str, Form(max_length=3000)] = "",
) -> CaseDraft:
    if (pdf is None) == (not source_version_id):
        raise _draft_error(ModelError(422, "invalid_draft_source", "Upload a PDF or select a published case to copy."))
    try:
        pages = {}
        content_hash = ""
        if pdf is not None:
            try:
                content = await pdf.read(MAX_PDF_BYTES + 1)
            finally:
                await pdf.close()
            pages = await run_in_threadpool(extract_pdf_pages, content)
            content_hash = sha256(content).hexdigest()
        inputs = ProfessorInputs(
            teaching_notes=teaching_notes.strip(), learning_objectives=[item.strip() for item in learning_objectives.splitlines() if item.strip()],
            dilemma=dilemma.strip(), extracted_pages=pages,
        )
        digest = sha256(json.dumps([
            "create", source_version_id, content_hash, inputs.model_dump(mode="json", exclude={"extracted_pages"}),
        ]).encode()).hexdigest()
        return await run_in_threadpool(
            create_draft, request.app.state.database_path, source_version_id, inputs, str(request_id), digest,
            request.state.draft_owner_id,
        )
    except ValidationError:
        raise _draft_error(ModelError(422, "invalid_professor_inputs", "Enter valid learning objectives.")) from None
    except ModelError as error:
        raise _draft_error(error) from None


@router.get("/stakeholder-templates")
def stakeholder_templates() -> dict[str, str]:
    return STAKEHOLDER_TEMPLATES


@router.get("/{draft_id}")
def read(draft_id: str, request: Request) -> CaseDraft:
    try:
        with connect(request.app.state.database_path) as connection:
            return get_draft(connection, draft_id)
    except ModelError as error:
        raise _draft_error(error) from None


def _claim(
    connection: sqlite3.Connection, draft_id: str, payload: DraftCommand, operation: str,
) -> tuple[CaseDraft | None, str | None]:
    request_id = str(payload.request_id)
    digest = sha256(f"{operation}:{payload.model_dump_json()}".encode()).hexdigest()
    previous = find_command(connection, "draft", draft_id, request_id, digest)
    if previous is not None:
        return None, previous
    draft = get_draft(connection, draft_id)
    if draft.revision != payload.expected_revision:
        raise ModelError(409, "stale_revision", "Reload the draft before making changes.")
    start_command(connection, "draft", draft_id, request_id, digest)
    return draft, None


@router.patch("/{draft_id}")
def edit(draft_id: str, payload: EditDraft, request: Request) -> CaseDraft:
    try:
        with connect(request.app.state.database_path) as connection, write_transaction(connection):
            draft, previous = _claim(connection, draft_id, payload, "edit")
            if previous is not None:
                return CaseDraft.model_validate_json(previous)
            if draft.status != "review":
                raise ModelError(409, "draft_not_editable", "The draft must be in review to edit it.")
            inputs = draft.professor_inputs.model_copy(update={
                "teaching_notes": payload.teaching_notes.strip(),
                "learning_objectives": [item.strip() for item in payload.learning_objectives if item.strip()],
                "dilemma": payload.dilemma.strip(),
            })
            validate_professor_inputs(inputs)
            updated = save_candidate(connection, draft, validate_candidate(draft, payload.candidate), inputs)
            finish_command(connection, "draft", draft_id, str(payload.request_id), updated.model_dump_json())
            return updated
    except ModelError as error:
        raise _draft_error(error) from None


@router.post("/{draft_id}/generate")
async def generate(draft_id: str, payload: DraftCommand, request: Request) -> CaseDraft:
    return await _run(draft_id, payload, request, "generate")


@router.post("/{draft_id}/publish")
async def publish(draft_id: str, payload: DraftCommand, request: Request) -> CasePreview:
    return await _run(draft_id, payload, request, "publish")


async def _run(draft_id: str, payload: DraftCommand, request: Request, operation: str):
    database: Path = request.app.state.database_path
    request_id = str(payload.request_id)
    try:
        with connect(database) as connection, write_transaction(connection):
            draft, previous = _claim(connection, draft_id, payload, operation)
            if previous is not None:
                return (CaseDraft if operation == "generate" else CasePreview).model_validate_json(previous)
            if operation == "publish" and draft.status not in ("review", "published"):
                raise ModelError(409, "draft_not_ready", "Generate the draft before approving it.")
    except ModelError as error:
        raise _draft_error(error) from None

    context = StudioContext(database, request.app.state.studio_model, ModelAttempt(draft_id, request_id, "draft", "drafting"))
    try:
        if operation == "generate":
            await run_studio(context, draft_id)
            with connect(database) as connection, write_transaction(connection):
                result = get_draft(connection, draft_id)
                finish_command(connection, "draft", draft_id, request_id, result.model_dump_json())
        else:
            output = await run_studio(context, draft_id, payload.expected_revision)
            with connect(database) as connection, write_transaction(connection):
                result = case_preview(get_case_version(connection, output["published_id"]))
                finish_command(connection, "draft", draft_id, request_id, result.model_dump_json())
        return result
    except ModelError as exc:
        error = exc
    except (sqlite3.Error, ValidationError):
        error = ModelError(503, "studio_unavailable", "The draft update could not finish. Refresh before retrying.")
    with connect(database) as connection:
        fail_command(connection, "draft", draft_id, request_id, error)
    raise _draft_error(error) from None
