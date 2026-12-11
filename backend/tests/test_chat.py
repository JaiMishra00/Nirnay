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
from app.models.schemas import ModelError, ModelReply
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


def start_room(client: TestClient, case_id: str = CASE_ID) -> tuple[str, dict[str, str]]:
    response = client.post("/api/sessions", json={"caseVersionId": case_id})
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


def test_prompt_history_shares_speakers_but_excludes_unavailable_evidence_and_reply_text(client, model):
    path, headers = start_room(client)
    responses = []
    for revision, (recipient, question) in enumerate([
        ("operations", "What about overtime?"),
        ("brand", "What about exclusivity?"),
        ("operations", "Which bottleneck matters for overtime and exclusivity?"),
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
        {"role": "stakeholder", "speakerId": "operations", "kind": "perspective", "factIds": ["shift-pilot"]},
        {"role": "student", "text": second_student["text"]},
        {"role": "stakeholder", "speakerId": "brand", "kind": "perspective", "factIds": []},
    ]
    assert operations_reply["text"] not in model.calls[-1].messages[-1][1]
    assert "client-interviews" not in model.calls[-1].messages[-1][1]


@pytest.mark.parametrize("failure", [
    "invented_id", "locked_id", "unauthorized_id", "free_text", "wrong_kind", "malformed_reply", "provider_timeout",
])
def test_invalid_model_output_falls_back_but_timeout_leaves_no_turn(client, model, database, failure, caplog):
    def fail(input_):
        assert input_.fact_ids == ("shift-pilot",)
        if failure == "provider_timeout":
            raise ModelError(503, failure, "The stakeholder reply timed out.")
        if failure == "malformed_reply":
            return ModelReply.model_construct(kind="perspective", fact_ids=[])
        if failure == "free_text":
            return {"kind": "perspective", "factIds": ["shift-pilot"], "reply": "An invented case fact."}
        if failure == "wrong_kind":
            return ModelReply(kind="challenge", fact_ids=["shift-pilot"])
        fact_id = {"invented_id": "made-up", "locked_id": "allocation-review", "unauthorized_id": "client-interviews"}[failure]
        return ModelReply(kind="perspective", fact_ids=[fact_id])

    path, headers = start_room(client)
    before = client.get(path, headers=headers).json()
    payload = message(stakeholderId="operations", discuss=failure != "provider_timeout")
    model.respond = fail
    sent = client.post(f"{path}/messages", headers=headers, json=payload)
    if failure != "provider_timeout":
        assert sent.status_code == 200
        _, fallback = sent.json()["messages"]
        assert fallback["evidenceFallback"] is True
        assert fallback["senderName"] == "Case evidence"
        assert "stakeholderId" not in fallback
        assert [citation["factId"] for citation in fallback["citations"]] == ["shift-pilot"]
        assert "invented" not in fallback["text"]
        assert sent.json()["view"]["revision"] == 1
        assert client.get(path, headers=headers).json() == sent.json()["view"]
        assert client.post(f"{path}/messages", headers=headers, json=payload).json() == sent.json()
        assert len(model.calls) == 1
        reason = {
            "free_text": "invalid_reply_schema", "malformed_reply": "invalid_reply_schema",
            "wrong_kind": "wrong_contribution_type",
        }.get(failure, "citation_outside_supplied_evidence")
        assert f"mode=fake position=first reason={reason}" in caplog.text
        return
    assert sent.status_code == 503
    assert sent.json()["detail"]["code"] == "provider_timeout"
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
        return ModelReply(kind="perspective", fact_ids=[exhibit["id"]])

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


def test_finance_and_operations_offer_distinct_prompts_with_the_same_evidence(client):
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
    assert "which costs or financial assumptions" in finance
    assert "what would you verify about staffing, training, or quality" in operations


def test_legacy_reply_still_loads_but_its_free_text_stays_out_of_model_context(client, model, database):
    path, headers = start_room(client)
    first = client.post(f"{path}/messages", headers=headers, json=message(stakeholderId="operations")).json()
    reply_id = first["messages"][1]["id"]
    legacy_text = "An older stakeholder reply could contain free-form advice."
    with connect(database) as connection:
        connection.execute("UPDATE events SET payload_json = ? WHERE id = ?", (
            json.dumps({"stakeholderId": "operations", "text": legacy_text, "factIds": ["shift-pilot"]}), reply_id,
        ))
    assert client.get(path, headers=headers).json()["chat"][1]["text"] == legacy_text

    response = client.post(f"{path}/messages", headers=headers, json=message(revision=1, stakeholderId="finance"))
    assert response.status_code == 200
    prompt = json.loads(model.calls[-1].messages[-1][1])
    assert prompt["history"][-1] == {
        "role": "stakeholder", "speakerId": "operations", "kind": "perspective", "factIds": ["shift-pilot"],
    }
    assert legacy_text not in model.calls[-1].messages[-1][1]


@pytest.mark.parametrize("kind", ["support", "challenge"])
def test_discussion_links_two_speakers_and_replays_or_rewinds_as_one_turn(client, model, kind):
    def respond(input_):
        prompt = json.loads(input_.messages[-1][1])
        if "previousContribution" in prompt:
            previous = prompt["previousContribution"]
            assert previous["speakerId"] == "operations"
            assert previous["factIds"] == ["shift-pilot"]
            assert prompt["speaker"]["role"] == "Finance"
            return ModelReply(kind=kind, fact_ids=["shift-pilot"])
        return ModelReply(kind="perspective", fact_ids=["shift-pilot"])

    model.respond = respond
    path, headers = start_room(client)
    before = client.get(path, headers=headers).json()
    payload = message("What about overtime for the second shift?", stakeholderId="operations", discuss=True)
    sent = client.post(f"{path}/messages", headers=headers, json=payload)
    assert sent.status_code == 200
    result = sent.json()
    student, first, second = result["messages"]
    assert first["stakeholderId"] == "operations"
    assert second["stakeholderId"] == "finance"
    assert second["replyToId"] == first["id"]
    assert second["responseType"] == kind
    assert result["view"]["revision"] == 1
    assert result["view"]["chat"] == [student, first, second]
    assert client.get(path, headers=headers).json() == result["view"]
    assert client.post(f"{path}/messages", headers=headers, json=payload).json() == result
    assert client.post(f"{path}/messages", headers=headers, json={**payload, "discuss": False}).status_code == 409
    assert len(model.calls) == 2

    rewind = client.post(f"{path}/rewind", headers=headers, json={
        "requestId": str(uuid4()), "expectedRevision": 1, "checkpointId": before["checkpoints"][0]["id"],
    })
    assert rewind.status_code == 200
    assert rewind.json()["chat"] == []
    assert client.post(f"{path}/messages", headers=headers, json=payload).status_code == 409
    assert len(model.calls) == 2


@pytest.mark.parametrize(("failure", "outcome"), [
    ("abstain", "no_supported_response"), ("provider_timeout", "unavailable"),
    ("budget_exhausted", "unavailable"), ("invalid_citation", "unavailable"),
])
def test_discussion_saves_first_reply_if_second_cannot_contribute(client, model, failure, outcome):
    def respond(input_):
        if "previousContribution" not in json.loads(input_.messages[-1][1]):
            return ModelReply(kind="perspective", fact_ids=["shift-pilot"])
        if failure == "abstain":
            return ModelReply(kind="insufficient_evidence", fact_ids=[])
        if failure == "invalid_citation":
            return ModelReply(kind="challenge", fact_ids=["allocation-review"])
        raise ModelError(429 if failure == "budget_exhausted" else 503, failure, "Could not respond.")

    model.respond = respond
    path, headers = start_room(client)
    payload = message(stakeholderId="operations", discuss=True)
    sent = client.post(f"{path}/messages", headers=headers, json=payload)
    assert sent.status_code == 200
    student, first = sent.json()["messages"]
    assert first["discussionOutcome"] == outcome
    assert first["citations"][0]["factId"] == "shift-pilot"
    assert client.get(path, headers=headers).json()["chat"] == [student, first]
    assert client.post(f"{path}/messages", headers=headers, json=payload).json() == sent.json()
    assert len(model.calls) == 2


@pytest.mark.parametrize(("question", "recipient", "outcome", "calls"), [
    ("What about exclusivity?", "brand", "no_eligible_stakeholder", 1),
    ("What about exclusivity?", "operations", "no_supported_response", 0),
])
def test_discussion_skips_second_call_without_eligible_evidence(
    client, model, database, tmp_path, question, recipient, outcome, calls,
):
    case = json.loads(CURATED_FIXTURE.read_bytes())
    case.update(id="limited-case-v1", caseId="limited-case")
    for stakeholder in case["stakeholders"]:
        if stakeholder["id"] != "brand" and "client-interviews" in stakeholder["evidenceIds"]:
            stakeholder["evidenceIds"].remove("client-interviews")
    fixture = tmp_path / "limited-case.json"
    fixture.write_text(json.dumps(case), encoding="utf-8")
    seed_case(database, fixture)
    path, headers = start_room(client, case["id"])
    sent = client.post(f"{path}/messages", headers=headers, json=message(question, stakeholderId=recipient, discuss=True))
    assert sent.status_code == 200
    assert len(sent.json()["messages"]) == 2
    assert sent.json()["messages"][1]["discussionOutcome"] == outcome
    assert len(model.calls) == calls


def test_second_speaker_can_add_distinct_evidence_without_receiving_first_speakers_exhibit(
    client, model, database, tmp_path,
):
    case = json.loads(CURATED_FIXTURE.read_bytes())
    case.update(id="separate-evidence-v1", caseId="separate-evidence")
    strategy = next(person for person in case["stakeholders"] if person["id"] == "strategy")
    strategy["evidenceIds"].remove("client-interviews")
    fixture = tmp_path / "separate-evidence.json"
    fixture.write_text(json.dumps(case), encoding="utf-8")
    seed_case(database, fixture)
    path, headers = start_room(client, case["id"])
    sent = client.post(f"{path}/messages", headers=headers,
                       json=message("What about exclusivity and overtime?", stakeholderId="brand", discuss=True))
    assert sent.status_code == 200
    _, first, second = sent.json()["messages"]
    assert first["citations"][0]["factId"] == "client-interviews"
    assert second["citations"][0]["factId"] == "shift-pilot"
    prompt = json.loads(model.calls[-1].messages[-1][1])
    assert prompt["previousContribution"]["speakerId"] == "brand"
    assert prompt["previousContribution"]["factIds"] == []
    assert "client-interviews" not in model.calls[-1].messages[-1][1]
    assert "Repeat clients in the case interviews" not in model.calls[-1].messages[-1][1]
