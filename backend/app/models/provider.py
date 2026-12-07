from collections.abc import Callable
from typing import Any, Protocol

from httpx import Client
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from openai import (
    APIError,
    APITimeoutError,
    ContentFilterFinishReasonError,
    LengthFinishReasonError,
    RateLimitError,
)
from pydantic import ValidationError

from app.config import Settings
from app.models.schemas import ModelAttempt, ModelError, ModelReply, ReplyInput, invalid_reply


class SpendGuard(Protocol):
    def invoke(
        self, attempt: ModelAttempt, input_: ReplyInput, max_output_tokens: int,
        call: Callable[[], AIMessage],
    ) -> AIMessage:
        """Reserve before calling and reconcile using the raw message's usage."""
        ...


class OpenAIReplyModel:
    def __init__(
        self, settings: Settings, guard: SpendGuard, *, http_client: Client | None = None
    ):
        if not settings.openai_model.strip() or not (
            settings.openai_api_key and settings.openai_api_key.get_secret_value()
        ):
            raise ValueError("OpenAI requires a server-side model name and API key.")
        self.guard = guard
        self.max_output_tokens = settings.model_max_output_tokens
        self.model = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            timeout=settings.model_timeout_seconds,
            max_tokens=self.max_output_tokens,
            max_retries=0,
            use_responses_api=False,
            http_client=http_client,
        ).with_structured_output(
            ModelReply.model_json_schema(by_alias=True),
            method="json_schema",
            strict=True,
            include_raw=True,
        )

    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply:
        def call() -> AIMessage:
            result.update(self.model.invoke(list(input_.messages)))
            return result["raw"]

        result: dict[str, Any] = {}
        try:
            self.guard.invoke(attempt, input_, self.max_output_tokens, call)
        except APITimeoutError:
            raise ModelError(503, "provider_timeout", "The stakeholder reply timed out.") from None
        except RateLimitError:
            raise ModelError(429, "provider_rate_limit", "The model provider is rate limited.") from None
        except (ContentFilterFinishReasonError, LengthFinishReasonError, OutputParserException, ValidationError):
            raise invalid_reply() from None
        except APIError:
            raise ModelError(503, "provider_unavailable", "The model provider is unavailable.") from None

        try:
            return ModelReply.model_validate(result.get("parsed"))
        except ValidationError:
            raise invalid_reply() from None
