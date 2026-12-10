import json
from collections.abc import Callable

import httpx
import pytest
from langchain_core.messages import AIMessage
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app
from app.models.fake import FakeReplyModel
from app.models.provider import OpenAIReplyModel
from app.models.schemas import ModelAttempt, ModelError, ReplyInput


ATTEMPT = ModelAttempt("test-session", "test-request")
INPUT = ReplyInput(
    messages=(("system", "Keep the answer short"), ("human", "private student question")),
    fact_ids=("exhibit",),
)


class MockSpendGuard:
    def __init__(self):
        self.calls: list[ModelAttempt] = []

    def invoke(
        self, attempt: ModelAttempt, input_: ReplyInput, max_output_tokens: int,
        call: Callable[[], AIMessage],
    ) -> AIMessage:
        assert input_ == INPUT
        assert max_output_tokens == 256
        self.calls.append(attempt)
        return call()


@pytest.mark.parametrize(
    ("outcome", "code"),
    [
        ("valid", None),
        ("malformed", "invalid_model_reply"),
        ("truncated", "invalid_model_reply"),
        ("blank", "invalid_model_reply"),
        ("timeout", "provider_timeout"),
        ("rate_limit", "provider_rate_limit"),
    ],
)
def test_openai_adapter_uses_one_guarded_mock_call(outcome, code, caplog, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "https://mock.invalid/v1")
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"
        assert body.get("max_completion_tokens", body.get("max_tokens")) == 256
        assert request.extensions["timeout"]["read"] == 2
        if outcome == "timeout":
            raise httpx.ReadTimeout("private student question", request=request)
        if outcome == "rate_limit":
            return httpx.Response(429, json={"error": {"message": "private provider detail"}})
        payload = {"status": "grounded", "reply": "I'd hold output steady.", "factIds": ["exhibit"],
                   "evidenceQuotes": [{"factId": "exhibit", "quote": "Capacity is capped."}]}
        if outcome == "blank":
            payload["reply"] = " "
        return httpx.Response(200, json={
            "id": "mock-completion",
            "object": "chat.completion",
            "created": 0,
            "model": "mock-model",
            "choices": [{
                "index": 0, "finish_reason": "length" if outcome == "truncated" else "stop",
                "message": {
                    "role": "assistant",
                    "content": "{invalid" if outcome == "malformed" else json.dumps(payload),
                },
            }],
        })

    settings = Settings(
        _env_file=None, openai_model="mock-model", openai_api_key=SecretStr("mock-secret"),
        model_timeout_seconds=2, model_max_output_tokens=256,
    )
    guard = MockSpendGuard()
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        model = OpenAIReplyModel(settings, guard, http_client=client)
        if code is None:
            reply = model.reply(INPUT, ATTEMPT)
            assert reply.fact_ids == ["exhibit"]
            assert reply.reply == "I'd hold output steady."
            assert reply.evidence_quotes[0].quote == "Capacity is capped."
        else:
            with pytest.raises(ModelError) as error:
                model.reply(INPUT, ATTEMPT)
            assert error.value.code == code
            assert "private" not in str(error.value)

    assert guard.calls == [ATTEMPT]
    assert len(requests) == 1
    assert "private student question" not in caplog.text
    assert "mock-secret" not in caplog.text


def test_fake_mode_needs_no_key_and_openai_requires_guard(monkeypatch) -> None:
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("DECISION_ROOM_OPENAI_API_KEY", "")
    assert isinstance(create_app().state.reply_model, FakeReplyModel)

    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "openai")
    monkeypatch.setenv("DECISION_ROOM_MODEL_BUDGET_MICROUSD", "0")
    with pytest.raises(RuntimeError, match="enforced spend guard"):
        create_app()
