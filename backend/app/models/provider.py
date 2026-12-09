from collections.abc import Callable
import json
from typing import Any, Protocol

from httpx import Client
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from openai import (
    APIError,
    APITimeoutError,
    AuthenticationError,
    ContentFilterFinishReasonError,
    LengthFinishReasonError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError
from langsmith import tracing_context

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
        self.client = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            timeout=settings.model_timeout_seconds,
            max_tokens=self.max_output_tokens,
            max_retries=0,
            use_responses_api=False,
            http_client=http_client,
        )
        self.model = self.client.with_structured_output(
            ModelReply.model_json_schema(by_alias=True),
            method="json_schema",
            strict=True,
            include_raw=True,
        )

    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply:
        return self._invoke(self.model, ModelReply, input_, attempt)

    def structured[T: BaseModel](
        self, output: type[T], system: str, data: str, attempt: ModelAttempt,
    ) -> T:
        schema = output.model_json_schema(by_alias=True)
        model = self.client.with_structured_output(schema, method="function_calling", include_raw=True)
        return self._invoke(model, output, ReplyInput((("system", system), ("human", data)), ()), attempt,
                            schema=json.dumps(schema))

    def _invoke[T: BaseModel](
        self, model: Any, output: type[T], input_: ReplyInput, attempt: ModelAttempt, *, schema: str = "",
    ) -> T:
        def call() -> AIMessage:
            result.update(model.invoke(list(input_.messages)))
            return result["raw"]

        result: dict[str, Any] = {}
        try:
            measured_input = ReplyInput((*input_.messages, ("schema", schema)), ()) if schema else input_
            with tracing_context(enabled=False):
                self.guard.invoke(attempt, measured_input, self.max_output_tokens, call)
        except APITimeoutError:
            raise ModelError(503, "provider_timeout", "The model request timed out.") from None
        except AuthenticationError:
            raise ModelError(503, "provider_unavailable",
                             "OpenAI rejected the configured API key. Update Nirnay's .env and restart the app.") from None
        except (NotFoundError, PermissionDeniedError):
            raise ModelError(503, "provider_unavailable",
                             "This OpenAI project does not have access to the configured model.") from None
        except RateLimitError as error:
            if error.code in {"insufficient_quota", "billing_hard_limit_reached"}:
                raise ModelError(429, "provider_rate_limit",
                                 "The OpenAI project has insufficient API quota. Check its billing or project limits.") from None
            raise ModelError(429, "provider_rate_limit", "The model provider is rate limited.") from None
        except (ContentFilterFinishReasonError, LengthFinishReasonError, OutputParserException, ValidationError):
            raise invalid_reply() from None
        except APIError:
            raise ModelError(503, "provider_unavailable", "The model provider is unavailable.") from None

        try:
            return output.model_validate(result.get("parsed"))
        except ValidationError:
            raise invalid_reply() from None
