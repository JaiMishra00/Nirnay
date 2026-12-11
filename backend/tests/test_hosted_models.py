import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.cases.seed import seed_case
from app.models.cloud import HostedModel
from app.storage.database import connect


@pytest.mark.parametrize(("mode", "key_header", "output_tokens"), [
    ("gemini", "x-goog-api-key", 29),
    ("anthropic", "x-api-key", 21),
    ("cline", "authorization", 21),
])
@pytest.mark.parametrize("discuss", [False, True])
def test_hosted_boardroom_reply_uses_own_endpoint_key_and_budget(tmp_path, monkeypatch, mode, key_header, output_tokens, discuss):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", mode)
    monkeypatch.setenv(f"DECISION_ROOM_{mode.upper()}_API_KEY", mode + "-mock-key")
    monkeypatch.setenv(f"DECISION_ROOM_{mode.upper()}_INPUT_RATE", "300000")
    monkeypatch.setenv(f"DECISION_ROOM_{mode.upper()}_OUTPUT_RATE", "2500000")
    monkeypatch.setenv(f"DECISION_ROOM_{mode.upper()}_PROVIDER_INPUT_CEILING", "1048576")
    monkeypatch.setenv("DECISION_ROOM_MODEL_BUDGET_MICROUSD", "320000")
    monkeypatch.setenv("DECISION_ROOM_MODEL_MAX_OUTPUT_TOKENS", "1024")
    monkeypatch.setenv("DECISION_ROOM_MODEL_INPUT_RATE", "9999999")
    requests = []

    def respond(request):
        requests.append(request.url.host)
        assert request.headers[key_header] == ("Bearer " if mode == "cline" else "") + mode + "-mock-key"
        payload = json.loads(request.content)
        if mode == "gemini":
            prompt = payload["contents"][0]["parts"][0]["text"]
        else:
            prompt = payload["messages"][-1]["content"]
        data = json.loads(prompt)
        fact = next(item for item in data["evidence"] if item["id"] == "production-baseline")
        answer = json.dumps({"kind": "support" if "previousContribution" in data else "perspective",
                             "factIds": [fact["id"]]})
        if mode == "gemini":
            assert request.url.host == "generativelanguage.googleapis.com"
            assert request.url.path.endswith(":generateContent")
            assert payload["generationConfig"]["responseJsonSchema"]["required"]
            assert payload["generationConfig"]["maxOutputTokens"] == 1024
            return httpx.Response(200, json={
                "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": answer}]}}],
                "usageMetadata": {"promptTokenCount": 200, "candidatesTokenCount": 21,
                                  "thoughtsTokenCount": 8, "totalTokenCount": 229},
            })

        if mode == "cline":
            assert request.url.host == "api.cline.bot"
            assert request.headers["x-response-format"] == "openai"
            assert payload["model"] == "openai/gpt-5.4-mini"
            assert payload["max_tokens"] == 1024
            return httpx.Response(200, json={
                "choices": [{"finish_reason": "stop", "message": {"content": answer}}],
                "usage": {"prompt_tokens": 200, "completion_tokens": 21},
            })

        assert request.url.host == "api.anthropic.com"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert payload["output_config"]["format"]["schema"]["additionalProperties"] is False
        assert payload["max_tokens"] == 1024
        return httpx.Response(200, json={
            "stop_reason": "end_turn", "content": [{"type": "text", "text": answer}],
            "usage": {"input_tokens": 200, "output_tokens": 21},
        })

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(main, "HostedModel", lambda settings, guard: HostedModel(settings, guard, transport=transport))
    database = tmp_path / "hosted.sqlite"
    seed_case(database)
    with TestClient(main.create_app(database)) as client:
        assert client.get("/api/model-status").json() == {"mode": mode}
        started = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
        reply = client.post(f"/api/sessions/{started['sessionId']}/messages",
                            headers={"Authorization": "Bearer " + started["accessSecret"]}, json={
                                "requestId": str(uuid4()), "expectedRevision": 0,
                                "text": "What limits capacity?", "stakeholderId": "operations",
                                "discuss": discuss,
                            })
        assert reply.status_code == 200
        assert reply.json()["messages"][1]["citations"][0]["factId"] == "production-baseline"
        if discuss:
            assert reply.json()["messages"][2]["responseType"] == "support"

    count = 2 if discuss else 1
    assert len(requests) == count
    with connect(database) as connection:
        usage = connection.execute("SELECT status, actual_microusd, output_tokens FROM model_usage").fetchall()
    assert [tuple(row) for row in usage] == [("reconciled", 60 + (output_tokens * 5 + 1) // 2, output_tokens)] * count
