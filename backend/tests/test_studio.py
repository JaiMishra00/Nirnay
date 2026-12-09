from unittest.mock import Mock
from uuid import uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.cases.pdf_parser import extract_pdf_pages
from app.cases.seed import seed_case
from app.main import create_app
from app.models.schemas import ModelError
from app.storage.database import connect
from app.workflows.studio import fake_studio_model


def sample_pdf(text="Production has reached its scheduled capacity.", *, encrypted=False, page_count=1):
    with pymupdf.open() as document:
        for _ in range(page_count):
            page = document.new_page()
            if text:
                page.insert_text((50, 50), text)
        options = {"encryption": pymupdf.PDF_ENCRYPT_AES_256, "user_pw": "example"} if encrypted else {}
        return document.tobytes(**options)


@pytest.mark.parametrize(("content", "code"), [
    (b"not a PDF", "invalid_pdf"),
    (b"%PDF-1.7 invalid", "invalid_pdf"),
    (sample_pdf(""), "pdf_no_text"),
    (sample_pdf(encrypted=True), "encrypted_pdf"),
    (sample_pdf(page_count=21), "pdf_too_many_pages"),
    (b"x" * (10 * 1024 * 1024 + 1), "pdf_too_large"),
])
def test_rejects_unsupported_pdf(content, code):
    with pytest.raises(ModelError) as error:
        extract_pdf_pages(content)
    assert error.value.code == code


def command(revision, **fields):
    return {"requestId": str(uuid4()), "expectedRevision": revision, **fields}


def intake(client, *, copy=False):
    fields = {
        "requestId": str(uuid4()), "learningObjectives": "Use exhibits\nCompare trade-offs",
        "dilemma": "Should the firm add capacity?", "teachingNotes": "PRIVATE NOTE",
    }
    if copy:
        request = {"data": dict(fields, sourceVersionId="price-of-growth-v1")}
    else:
        request = {"data": fields, "files": {"pdf": ("case.pdf", sample_pdf(), "application/pdf")}}
    response = client.post("/api/drafts", **request)
    assert response.status_code == 201, response.text
    assert client.post("/api/drafts", **request).json() == response.json()
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_pdf_review_survives_restart_edits_and_idempotent_publication(tmp_path):
    database = tmp_path / "studio.sqlite"
    seed_case(database)
    app = create_app(database)
    study_model = Mock(wraps=fake_studio_model)
    app.state.studio_model = study_model
    with TestClient(app) as client:
        draft = intake(client)
        route = f"/api/drafts/{draft['id']}"
        assert draft["professorInputs"]["extractedPages"]["1"] == "Production has reached its scheduled capacity."
        generate = command(0)
        response = client.post(f"{route}/generate", json=generate)
        assert response.status_code == 200, response.text
        generated = response.json()
        assert generated["status"] == "review"
        assert generated["revision"] == 1
        assert client.post(f"{route}/generate", json=generate).json() == generated
        assert len(client.get("/api/cases").json()) == 1
        study_model.assert_called_once()

    restarted = create_app(database)
    restarted.state.studio_model = study_model
    with TestClient(restarted) as client:
        assert client.get(route).json() == generated
        candidate = generated["candidate"]
        candidate["title"] = "Capacity investment review"
        edit = command(1, candidate=candidate, learningObjectives=["Compare trade-offs"],
                       teachingNotes="PRIVATE NOTE", dilemma="Should the firm expand?")
        candidate["facts"][0]["source"]["page"] = 99
        invalid = client.patch(route, json=edit)
        assert invalid.status_code == 422
        assert invalid.json()["detail"]["fields"][0]["field"] == "facts.0.source.page"
        candidate["facts"][0]["source"]["page"] = 1
        edited = client.patch(route, json=edit)
        assert edited.status_code == 200, edited.text
        assert edited.json()["revision"] == 2
        assert client.post(f"{route}/publish", json=command(1)).status_code == 409
        publish = command(2)
        response = client.post(f"{route}/publish", json=publish)
        assert response.status_code == 200, response.text
        published = response.json()
        assert client.post(f"{route}/publish", json=publish).json() == published
        assert client.post(f"{route}/publish", json=command(2)).json() == published
        public = client.post("/api/sessions", json={"caseVersionId": published["caseVersionId"]})
        assert public.status_code == 201
        assert public.json()["view"]["title"] == "Capacity investment review"
        assert "PRIVATE NOTE" not in public.text
        assert "learningObjectives" not in public.text
        study_model.assert_called_once()

    with connect(database) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM case_versions WHERE source_draft_id = ?", (draft["id"],),
        ).fetchone()[0] == 1


def test_curated_copy_never_calls_model_and_keeps_open_session_pinned(tmp_path):
    database = tmp_path / "copy.sqlite"
    seed_case(database)
    app = create_app(database)
    app.state.studio_model = Mock(side_effect=AssertionError("Copy must bypass generation"))
    with TestClient(app) as client:
        original = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
        draft = intake(client, copy=True)
        route = f"/api/drafts/{draft['id']}"
        generated = client.post(f"{route}/generate", json=command(0))
        assert generated.status_code == 200, generated.text
        new = client.post(f"{route}/publish", json=command(1))
        assert new.status_code == 200, new.text
        assert new.json()["caseVersionId"] != original["view"]["caseVersionId"]
        assert client.get(
            f"/api/sessions/{original['sessionId']}", headers={"Authorization": f"Bearer {original['accessSecret']}"},
        ).json()["caseVersionId"] == "price-of-growth-v1"
        app.state.studio_model.assert_not_called()


def test_publication_retries_pending_graph_step_without_regenerating(tmp_path):
    database = tmp_path / "studio.sqlite"
    app = create_app(database)
    app.state.studio_model = Mock(wraps=fake_studio_model)
    with TestClient(app) as client:
        draft = intake(client)
        route = f"/api/drafts/{draft['id']}"
        assert client.post(f"{route}/generate", json=command(0)).status_code == 200
        with connect(database) as connection:
            connection.execute(
                """CREATE TRIGGER reject_publish BEFORE INSERT ON case_versions
                   BEGIN SELECT RAISE(ABORT, 'simulated write failure'); END"""
            )
        rejected = client.post(f"{route}/publish", json=command(1))
        assert rejected.status_code == 503
        assert client.get(route).json()["status"] == "review"
        assert client.get("/api/cases").json() == []
        with connect(database) as connection:
            connection.execute("DROP TRIGGER reject_publish")
        recovered = client.post(f"{route}/publish", json=command(1))
        assert recovered.status_code == 200, recovered.text
        assert len(client.get("/api/cases").json()) == 1
        app.state.studio_model.assert_called_once()
