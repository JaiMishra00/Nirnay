import json
import sqlite3
from pathlib import Path
from uuid import uuid4

from pydantic import JsonValue, ValidationError

from app.cases.schemas import CaseDraft, CaseVersion, ProfessorInputs
from app.models.schemas import ModelError
from app.storage.commands import find_command, finish_command, start_command
from app.storage.database import connect, write_transaction
from app.storage.repositories import get_case_version


class InvalidCandidate(ModelError):
    def __init__(self, errors: list[dict[str, str]]):
        super().__init__(422, "invalid_draft", "Review the highlighted draft fields.")
        self.errors = errors


def validate_candidate(draft: CaseDraft, candidate: dict[str, JsonValue]) -> CaseVersion:
    fields = {
        **candidate, "id": draft.id, "caseId": draft.id, "version": 1, "schemaVersion": 1,
    }
    try:
        case = CaseVersion.model_validate(fields)
    except ValidationError as error:
        raise InvalidCandidate([
            {"field": ".".join(map(str, item["loc"])) or "case", "message": item["msg"]}
            for item in error.errors(include_input=False, include_context=False, include_url=False)
        ]) from None
    for index, fact in enumerate(case.facts):
        if draft.source_version_id is None and fact.source.page not in draft.professor_inputs.extracted_pages:
            raise InvalidCandidate([{
                "field": f"facts.{index}.source.page",
                "message": "Choose a page with extractable text from the uploaded PDF.",
            }])
    return case


def validate_professor_inputs(inputs: ProfessorInputs) -> None:
    errors = []
    if not inputs.dilemma.strip():
        errors.append({"field": "professorInputs.dilemma", "message": "Enter a decision dilemma."})
    if not inputs.learning_objectives:
        errors.append({"field": "professorInputs.learningObjectives", "message": "Add at least one learning objective."})
    if errors:
        raise InvalidCandidate(errors)


def get_draft(connection: sqlite3.Connection, draft_id: str) -> CaseDraft:
    row = connection.execute(
        """SELECT d.*, v.id AS published_version_id FROM case_drafts d
           LEFT JOIN case_versions v ON v.source_draft_id = d.id AND v.approved_revision = d.revision
           WHERE d.id = ?""", (draft_id,),
    ).fetchone()
    if row is None:
        raise ModelError(404, "draft_not_found", "This draft could not be found.")
    return CaseDraft(
        id=row["id"], revision=row["revision"], status=row["status"],
        source_version_id=row["source_version_id"], published_version_id=row["published_version_id"],
        professor_inputs=ProfessorInputs.model_validate_json(row["professor_inputs_json"]),
        candidate=json.loads(row["candidate_json"]) if row["candidate_json"] is not None else None,
    )


def create_draft(
    path: Path, source_version_id: str | None, inputs: ProfessorInputs, request_id: str, request_hash: str,
    owner_id: str | None = None,
) -> CaseDraft:
    validate_professor_inputs(inputs)
    draft = CaseDraft(id=request_id, revision=0, status="intake",
                      source_version_id=source_version_id, professor_inputs=inputs)
    with connect(path) as connection, write_transaction(connection):
        owner = connection.execute("SELECT account_id FROM draft_owners WHERE draft_id = ?", (draft.id,)).fetchone()
        if owner and owner["account_id"] != owner_id:
            raise ModelError(404, "draft_not_found", "This draft could not be found.")
        previous = find_command(connection, "draft", draft.id, request_id, request_hash)
        if previous is not None:
            return CaseDraft.model_validate_json(previous)
        start_command(connection, "draft", draft.id, request_id, request_hash)
        if source_version_id and get_case_version(connection, source_version_id) is None:
            raise ModelError(404, "case_not_found", "Choose an available published case.")
        connection.execute(
            """INSERT INTO case_drafts (id, revision, status, source_version_id, professor_inputs_json)
               VALUES (?, ?, ?, ?, ?)""",
            (draft.id, draft.revision, draft.status, source_version_id, inputs.model_dump_json()),
        )
        if owner_id is not None:
            connection.execute("INSERT INTO draft_owners VALUES (?, ?)", (draft.id, owner_id))
        finish_command(connection, "draft", draft.id, request_id, draft.model_dump_json())
    return draft


def save_candidate(
    connection: sqlite3.Connection, draft: CaseDraft, candidate: CaseVersion, inputs: ProfessorInputs,
) -> CaseDraft:
    updated = connection.execute(
        """UPDATE case_drafts SET revision = revision + 1, status = 'review',
           candidate_json = ?, professor_inputs_json = ? WHERE id = ? AND revision = ? AND status = ?""",
        (candidate.model_dump_json(by_alias=True), inputs.model_dump_json(), draft.id, draft.revision, draft.status),
    )
    if updated.rowcount != 1:
        raise ModelError(409, "stale_revision", "Reload the draft before making changes.")
    return get_draft(connection, draft.id)


def publish_case(path: Path, draft_id: str, approved_revision: int) -> CaseVersion:
    with connect(path) as connection, write_transaction(connection):
        existing = connection.execute(
            "SELECT content_json FROM case_versions WHERE source_draft_id = ? AND approved_revision = ?",
            (draft_id, approved_revision),
        ).fetchone()
        if existing is not None:
            return CaseVersion.model_validate_json(existing["content_json"])

        draft = get_draft(connection, draft_id)
        if draft.revision != approved_revision:
            raise ModelError(409, "stale_revision", "Reload the draft before approving it.")
        if draft.status != "review" or draft.candidate is None:
            raise ModelError(409, "draft_not_ready", "Generate and review the draft before publishing.")
        validate_professor_inputs(draft.professor_inputs)
        candidate = validate_candidate(draft, draft.candidate)
        source = get_case_version(connection, draft.source_version_id) if draft.source_version_id else None
        case_id = source.case_id if source else draft.id
        version = connection.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM case_versions WHERE case_id = ?", (case_id,),
        ).fetchone()[0]
        published = candidate.model_copy(update={"id": str(uuid4()), "case_id": case_id, "version": version})
        connection.execute(
            """INSERT INTO case_versions
               (id, case_id, version, schema_version, content_json, source_draft_id, approved_revision)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (published.id, case_id, version, published.schema_version,
             published.model_dump_json(by_alias=True), draft.id, approved_revision),
        )
        connection.execute("UPDATE case_drafts SET status = 'published' WHERE id = ?", (draft.id,))
        return published
