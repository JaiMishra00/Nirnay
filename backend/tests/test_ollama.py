import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.cases.seed import seed_case
from app.config import Settings
from app.models.ollama import OllamaModel
from app.models.schemas import ModelAttempt, ModelError, ReplyInput


def test_ollama_sends_schema_and_validates_mocked_local_reply():
    def remote(request):
        assert request.url.host == "127.0.0.1"
        payload = json.loads(request.content)
        if request.url.path == "/api/show":
            assert payload == {"model": "gemma4:test"}
            return httpx.Response(200, json={"model_info": {}})
        assert request.url.path == "/api/chat"
        assert payload["messages"] == [{"role": "user", "content": "Why the waitlist?"}]
        assert "factIds" in payload["format"]["properties"]
        return httpx.Response(200, json={"message": {"content": json.dumps({
            "reply": "I'd review staffing.", "status": "grounded", "factIds": ["production-baseline"],
            "evidenceQuotes": [{"factId": "production-baseline", "quote": "Inspection is the bottleneck."}],
        })}})

    model = OllamaModel(Settings(ollama_model="gemma4:test"), transport=httpx.MockTransport(remote))
    reply = model.reply(ReplyInput((("human", "Why the waitlist?"),), ()), ModelAttempt("session", "request"))
    assert reply.fact_ids == ["production-baseline"]


def test_ollama_rejects_remote_alias_before_sending_case_data():
    def remote(request):
        assert request.url.path == "/api/show"
        return httpx.Response(200, json={"remote_model": "cloud-alias", "remote_host": "https://example.invalid"})

    model = OllamaModel(Settings(ollama_model="alias"), transport=httpx.MockTransport(remote))
    with pytest.raises(ModelError, match="locally installed"):
        model.reply(ReplyInput((("human", "Case data"),), ()), ModelAttempt("session", "request"))


def test_ollama_mode_grounds_chat_through_the_session_api(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "ollama")
    monkeypatch.setenv("DECISION_ROOM_OLLAMA_MODEL", "gemma4:fixture")

    def respond(request):
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"model_info": {}})
        payload = json.loads(request.content)
        question = json.loads(payload["messages"][1]["content"])
        fact = next(item for item in question["evidence"] if item["id"] == "production-baseline")
        return httpx.Response(200, json={"message": {"content": json.dumps({
            "status": "grounded", "reply": "I'd review staffing.", "factIds": [fact["id"]],
            "evidenceQuotes": [{"factId": fact["id"], "quote": fact["text"]}],
        })}})

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(main, "OllamaModel", lambda settings: OllamaModel(settings, transport=transport))
    database = tmp_path / "ollama.sqlite"
    seed_case(database)
    with TestClient(main.create_app(database)) as client:
        assert client.get("/api/model-status").json() == {"mode": "ollama"}
        started = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
        response = client.post(f"/api/sessions/{started['sessionId']}/messages",
                               headers={"Authorization": "Bearer " + started["accessSecret"]}, json={
                                   "requestId": str(uuid4()), "expectedRevision": 0,
                                   "text": "What is the capacity bottleneck?", "stakeholderId": "operations",
                               })
        assert response.status_code == 200
        assert response.json()["messages"][1]["citations"][0]["factId"] == "production-baseline"
