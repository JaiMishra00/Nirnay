import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.cases.schemas import CaseVersion
from app.cases.seed import CURATED_FIXTURE, seed_case
from app.main import create_app
from app.models.fake import FakeReplyModel
from app.models.schemas import EvidenceQuote, ModelError, ModelReply
from app.storage.database import connect


CASE_ID = "price-of-growth-v1"


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "chat.sqlite"
    seed_case(path)
    return path


@pytest.fixture
def model() -> FakeReplyModel:
    return FakeReplyModel()


@pytest.fixture
def client(database, model, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    with TestClient(create_app(database, reply_model=model)) as client:
        yield client


def start_room(client: TestClient) -> tuple[str, dict[str, str]]:
    response = client.post("/api/sessions", json={"caseVersionId": CASE_ID})
    assert response.status_code == 201
    session = response.json()
    return f"/api/sessions/{session['sessionId']}", {"Authorization": f"Bearer {session['accessSecret']}"}


def message(text: str = "What about overtime?", revision: int = 0, **recipient) -> dict:
    return {"requestId": str(uuid4()), "expectedRevision": revision, "text": text, **recipient}


def test_prompt_only_receives_matching_released_evidence_from_the_pinned_case(client, model, database, tmp_path):
    other_case_marker = "Synthetic evidence from a separate case."
    private_notes = "Private fixture note about overtime."
    private_pdf_text = "Private extracted page about overtime."
    other_case = json.loads(CURATED_FIXTURE.read_bytes())
    other_case.update(id="other-case-v1", caseId="other-case")
    pilot_data = next(fact for fact in other_case["facts"] if fact["id"] == "shift-pilot")
    pilot_data["text"] = other_case_marker
    other_case_file = tmp_path / "other-case.json"
    other_case_file.write_text(json.dumps(other_case), encoding="utf-8")
    seed_case(database, other_case_file)

    with connect(database) as connection:
        connection.execute(
            """
            INSERT INTO case_drafts (id, revision, status, source_version_id, professor_inputs_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("sample-draft", 0, "review", CASE_ID, json.dumps({
                "teachingNotes": private_notes, "extractedPages": {"1": private_pdf_text},
            })),
        )

    case = CaseVersion.model_validate_json(CURATED_FIXTURE.read_bytes())
    facts = {fact.id: fact for fact in case.facts}
    operations = next(person for person in case.stakeholders if person.id == "operations")
    path, headers = start_room(client)
    question = "How do overtime and exclusivity affect the verified weekly production rate?"
    response = client.post(f"{path}/messages", headers=headers, json=message(question, stakeholderId=operations.id))
    assert response.status_code == 200

    call, = model.calls
    prompt = json.loads(call.messages[-1][1])
    assert prompt["question"] == question
    assert prompt["speaker"] == {"name": operations.display_name, "role": operations.role, "persona": operations.persona}
    assert prompt["history"] == []
    supplied = {fact["id"]: fact for fact in prompt["evidence"]}
    assert set(call.fact_ids) == set(supplied)
    assert "shift-pilot" in supplied
    assert set(supplied) <= {"production-baseline", "shift-pilot"}
    for fact_id, supplied_fact in supplied.items():
        assert supplied_fact["text"] == facts[fact_id].text
        assert supplied_fact["source"] == facts[fact_id].source.model_dump(exclude_none=True)
    full_prompt = "\n".join(content for _, content in call.messages)
    for excluded in (
        other_case_marker, private_notes, private_pdf_text, facts["allocation-review"].text,
        facts["dealer-update"].text,
    ):
        assert excluded not in full_prompt
        assert excluded not in response.text
    assert facts["client-interviews"].text not in full_prompt
    assert facts["client-interviews"].text in response.text


@pytest.mark.parametrize("recipient", [{}, {"stakeholderId": None}])
def test_boardroom_uses_configured_default_and_commits_one_grounded_turn(client, model, recipient):
    case = CaseVersion.model_validate_json(CURATED_FIXTURE.read_bytes())
    speaker = next(person for person in case.stakeholders if person.id == case.default_stakeholder_id)
    source = next(fact for fact in case.facts if fact.id == "shift-pilot").source
    path, headers = start_room(client)
    payload = message("  What about overtime?  ", **recipient)
    sent = client.post(f"{path}/messages", headers=headers, json=payload)
    assert sent.status_code == 200
    result = sent.json()
    student, reply = result["messages"]
    assert student["senderName"] == "Student"
    assert student["text"] == "What about overtime?"
    assert student["citations"] == []
    assert reply["senderName"] == speaker.display_name
    assert reply["stakeholderId"] == speaker.id
    assert reply["citations"] == [{"factId": "shift-pilot", "source": source.model_dump(exclude_none=True)}]
    assert "raise the capacity index by 12 points" in reply["text"]
    assert "reduce the quoted wait by four weeks if" in reply["text"]
    assert "funds training and appoints a dedicated inspection lead" in reply["text"]
    assert result["view"]["chat"] == [student, reply]
    assert result["view"]["revision"] == 1

    replay = client.post(f"{path}/messages", headers=headers, json={**payload, "text": student["text"]})
    assert replay.json() == result
    assert client.get(path, headers=headers).json() == result["view"]
    assert len(model.calls) == 1


@pytest.mark.parametrize("question", ["How did the quasars oscillate?", "What about exclusivity?"])
def test_no_eligible_match_commits_an_uncited_fallback_without_calling_model(client, model, question):
    path, headers = start_room(client)
    sent = client.post(f"{path}/messages", headers=headers, json=message(question, stakeholderId="operations"))
    assert sent.status_code == 200
    result = sent.json()
    student, reply = result["messages"]
    assert student["text"] == question
    assert reply["stakeholderId"] == "operations"
    assert reply["citations"] == []
    assert "enough approved evidence" in reply["text"]
    assert client.get(path, headers=headers).json()["chat"] == result["messages"]
    assert result["view"]["revision"] == 1
    assert model.calls == []


def test_wrong_recipient_and_cross_session_secret_are_rejected_before_model_call(client, model):
    path, headers = start_room(client)
    _, other_headers = start_room(client)
    for unauthorized in ({}, other_headers):
        denied = client.post(f"{path}/messages", headers=unauthorized, json=message())
        assert denied.status_code == 401

    wrong_recipient = client.post(f"{path}/messages", headers=headers, json=message(stakeholderId="unknown"))
    assert wrong_recipient.status_code == 422
    assert wrong_recipient.json()["detail"]["code"] == "unknown_stakeholder"
    view = client.get(path, headers=headers).json()
    assert view["revision"] == 0
    assert view["chat"] == []
    assert model.calls == []


def test_prompt_history_includes_student_turns_and_only_the_responder_replies(client, model):
    path, headers = start_room(client)
    responses = []
    for revision, (recipient, question) in enumerate([
        ("operations", "What about overtime?"),
        ("brand", "What about exclusivity?"),
        ("operations", "Which bottleneck matters?"),
    ]):
        sent = client.post(f"{path}/messages", headers=headers, json=message(question, revision, stakeholderId=recipient))
        assert sent.status_code == 200
        responses.append(sent.json())

    first_student, operations_reply = responses[0]["messages"]
    second_student, brand_reply = responses[1]["messages"]
    assert brand_reply in responses[2]["view"]["chat"]
    assert len(model.calls) == 3
    prompt = json.loads(model.calls[-1].messages[-1][1])
    assert prompt["history"] == [
        {"role": "student", "text": first_student["text"]},
        {"role": "stakeholder", "text": operations_reply["text"]},
        {"role": "student", "text": second_student["text"]},
    ]


@pytest.mark.parametrize("failure", ["unsupplied_citation", "invented_quote", "missing_quote", "malformed_reply", "provider_timeout"])
def test_model_failure_leaves_no_partial_turn_and_requires_new_id(client, model, database, failure):
    def fail(input_):
        assert input_.fact_ids == ("shift-pilot",)
        if failure == "provider_timeout":
            raise ModelError(503, failure, "The stakeholder reply timed out.")
        if failure == "malformed_reply":
            return ModelReply.model_construct(status="grounded", reply="", fact_ids=["shift-pilot"])
        fact_id = "allocation-review" if failure == "unsupplied_citation" else "shift-pilot"
        quotes = [] if failure == "missing_quote" else [EvidenceQuote(fact_id=fact_id, quote="An invented fact.")]
        return ModelReply(status="grounded", reply="I'd review the pilot.", fact_ids=[fact_id], evidence_quotes=quotes)

    path, headers = start_room(client)
    before = client.get(path, headers=headers).json()
    payload = message(stakeholderId="operations")
    model.respond = fail
    sent = client.post(f"{path}/messages", headers=headers, json=payload)
    assert sent.status_code == 503
    assert sent.json()["detail"]["code"] == (failure if failure == "provider_timeout" else "invalid_model_reply")
    assert client.get(path, headers=headers).json() == before
    with connect(database) as connection:
        event_count = connection.execute(
            "SELECT COUNT(*) FROM events WHERE branch_id = ?", (before["activeBranchId"],)
        ).fetchone()[0]
    assert event_count == 0

    model.respond = None
    replay = client.post(f"{path}/messages", headers=headers, json=payload)
    assert replay.status_code == sent.status_code
    assert replay.json() == sent.json()
    assert len(model.calls) == 1

    retried = client.post(f"{path}/messages", headers=headers, json={**payload, "requestId": str(uuid4())})
    assert retried.status_code == 200
    assert retried.json()["view"]["revision"] == 1
    assert len(retried.json()["view"]["chat"]) == 2
    assert len(model.calls) == 2


def test_inflight_duplicate_makes_no_second_model_call(client, model):
    entered_model = Event()
    allow_reply = Event()

    def wait_for_release(input_):
        entered_model.set()
        assert allow_reply.wait(timeout=10)
        exhibit = json.loads(input_.messages[-1][1])["evidence"][0]
        quote = EvidenceQuote(fact_id=exhibit["id"], quote=exhibit["text"])
        return ModelReply(status="grounded", reply="I'd check the training plan.", fact_ids=[exhibit["id"]],
                          evidence_quotes=[quote])

    model.respond = wait_for_release
    path, headers = start_room(client)
    payload = message()
    with ThreadPoolExecutor(max_workers=1) as executor:
        first_send = executor.submit(client.post, f"{path}/messages", headers=headers, json=payload)
        try:
            assert entered_model.wait(timeout=10)
            duplicate = client.post(f"{path}/messages", headers=headers, json=payload)
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"]["code"] == "command_pending"
            view = client.get(path, headers=headers).json()
            assert view["revision"] == 0
            assert view["chat"] == []
        finally:
            allow_reply.set()
        completed = first_send.result(timeout=10)

    assert completed.status_code == 200
    assert len(model.calls) == 1
    assert len(completed.json()["view"]["chat"]) == 2


def test_capacity_question_answers_with_the_baseline_bottleneck(client):
    path, headers = start_room(client)
    sent = client.post(f"{path}/messages", headers=headers, json=message("What limits capacity?", stakeholderId="operations"))
    assert sent.status_code == 200
    reply = sent.json()["messages"][1]
    assert "hand-finishing and inspection share the same senior team" in reply["text"].casefold()
    assert "production-baseline" in {citation["factId"] for citation in reply["citations"]}


def test_finance_and_operations_offer_distinct_analysis_of_the_same_question(client):
    question = "What should we consider about overtime and training for a second shift?"
    replies = []
    for stakeholder in ("finance", "operations"):
        path, headers = start_room(client)
        sent = client.post(f"{path}/messages", headers=headers, json=message(question, stakeholderId=stakeholder))
        assert sent.status_code == 200
        reply = sent.json()["messages"][1]
        assert reply["stakeholderId"] == stakeholder
        assert [citation["factId"] for citation in reply["citations"]] == ["shift-pilot"]
        replies.append(reply["text"].casefold())

    finance, operations = replies
    assert "set an overtime ceiling" in finance
    assert "protect training time and assign a dedicated inspection lead" in operations
