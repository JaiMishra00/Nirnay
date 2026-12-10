import json
import re

import httpx
from langchain_core.messages import AIMessage
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.models.provider import SpendGuard
from app.models.schemas import InvalidDraftResponse, ModelAttempt, ModelError, ModelReply, ReplyInput, invalid_reply


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"
CLAUDE_URL = "https://api.anthropic.com/v1/messages"
CLINE_URL = "https://api.cline.bot/api/v1/chat/completions"


class HostedModel:
    """Hosted requests with common spend accounting and output validation."""

    def __init__(self, settings: Settings, guard: SpendGuard, *, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.guard = guard
        self.transport = transport
        self.gemini = settings.model_mode == "gemini"
        self.cline = settings.model_mode == "cline"
        self.provider = {"gemini": "Gemini", "anthropic": "Claude", "cline": "Cline"}[settings.model_mode]
        self.key_setting = f"DECISION_ROOM_{settings.model_mode.upper()}_API_KEY"
        self.model = getattr(settings, f"{settings.model_mode}_model")
        self.key = getattr(settings, f"{settings.model_mode}_api_key")

    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply:
        return self._generate(ModelReply, input_, attempt)

    def structured[T: BaseModel](self, output: type[T], system: str, data: str, attempt: ModelAttempt) -> T:
        return self._generate(output, ReplyInput((("system", system), ("human", data)), ()), attempt)

    def _generate[T: BaseModel](self, output: type[T], input_: ReplyInput, attempt: ModelAttempt) -> T:
        key = self.key.get_secret_value().strip() if self.key else ""
        if not key:
            raise ModelError(503, "provider_unavailable", f"Set {self.key_setting} in .env and restart Nirnay.")
        model_id = r"[A-Za-z0-9][A-Za-z0-9._-]*"
        if not re.fullmatch(f"{model_id}/{model_id}" if self.cline else model_id, self.model):
            raise ModelError(503, "provider_unavailable", f"Set a valid {self.provider} model ID in .env.")
        schema = output.model_json_schema(by_alias=True)
        schema_text = json.dumps(schema, separators=(",", ":"))
        drafting = attempt.scope_type == "draft"
        max_output = self.settings.hosted_draft_output_tokens if drafting else self.settings.model_max_output_tokens
        system = "\n".join(text for role, text in input_.messages if role == "system")
        user_text = "\n".join(text for role, text in input_.messages if role != "system")
        measured_input = ReplyInput((*input_.messages, ("schema", schema_text)), input_.fact_ids)

        def call() -> AIMessage:
            with httpx.Client(transport=self.transport, timeout=self.settings.model_timeout_seconds, trust_env=False) as client:
                if self.gemini:
                    response = client.post(f"{GEMINI_URL}/{self.model}:generateContent", headers={"x-goog-api-key": key},
                                           json=self._gemini_payload(system, user_text, schema, schema_text, max_output, drafting))
                elif self.cline:
                    response = client.post(CLINE_URL, headers={"Authorization": f"Bearer {key}", "X-Response-Format": "openai"},
                                           json={"model": self.model, "stream": False, "max_tokens": max_output,
                                                 "messages": [
                                                     {"role": "system", "content": f"{system}\nReturn one JSON object following this schema, with no Markdown:\n{schema_text}"},
                                                     {"role": "user", "content": user_text},
                                                 ]})
                else:
                    response = client.post(CLAUDE_URL, headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                                           json=self._claude_payload(system, user_text, schema, schema_text, max_output, drafting))
            self._check_status(response)
            result = response.json()
            if self.cline:
                return self._cline_reply(result)
            return self._gemini_reply(result) if self.gemini else self._claude_reply(result)

        try:
            # The GPT-5.4 mini route enforces max_tokens. Use the full provider
            # ceiling for other Cline routes whose output cap has not been verified.
            reserved_output = (
                self.settings.cline_provider_output_ceiling
                if self.cline and self.model != "openai/gpt-5.4-mini"
                else max_output
            )
            message = self.guard.invoke(attempt, measured_input, reserved_output, call)
            return output.model_validate_json(message.content)
        except httpx.TimeoutException:
            raise ModelError(503, "provider_timeout", f"{self.provider} did not respond before the timeout.") from None
        except httpx.HTTPError:
            raise ModelError(503, "provider_unavailable", f"Could not reach the {self.provider} API.") from None
        except ValidationError as error:
            if drafting:
                issues = [f"{'.'.join(map(str, item['loc'])) or 'JSON object'}: {item['type']}"
                          for item in error.errors(include_input=False, include_context=False, include_url=False)[:8]]
                raise InvalidDraftResponse(issues) from None
            raise invalid_reply() from None
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            if drafting:
                raise InvalidDraftResponse(["Return one complete JSON object."]) from None
            raise invalid_reply() from None

    def _gemini_payload(self, system, user_text, schema, schema_text, max_output, drafting):
        generation = {"maxOutputTokens": max_output, "responseMimeType": "application/json"}
        if drafting:
            system = f"{system}\nReturn only JSON that follows this schema:\n{schema_text}"
        else:
            generation["responseJsonSchema"] = schema
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user_text}]}],
            "generationConfig": generation,
        }

    def _claude_payload(self, system, user_text, schema, schema_text, max_output, drafting):
        payload = {"model": self.model, "max_tokens": max_output, "system": system,
                   "messages": [{"role": "user", "content": user_text}]}
        if drafting:
            # Case drafts contain maps with case-specific keys that Claude's JSON grammar cannot enumerate.
            payload["system"] = f"{system}\nReturn only a JSON object that follows this schema:\n{schema_text}"
        else:
            payload["output_config"] = {"format": {"type": "json_schema", "schema": _claude_schema(schema)}}
        if self.model == "claude-haiku-5-5":
            payload.setdefault("output_config", {})["effort"] = "low"
        return payload

    def _check_status(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        if response.status_code in (401, 403):
            raise ModelError(503, "provider_unavailable",
                             f"{self.provider} rejected the key or project permissions. Check {self.key_setting}.")
        if response.status_code == 400 and self.gemini and "API_KEY_INVALID" in response.text:
            raise ModelError(503, "provider_unavailable", f"Gemini rejected the key configured in {self.key_setting}.")
        if response.status_code == 404:
            raise ModelError(503, "provider_unavailable", f"{self.provider} could not find the configured model.")
        if response.status_code == 429:
            raise ModelError(429, "provider_rate_limit", f"{self.provider} reached its quota or rate limit.")
        if response.status_code == 402 and self.cline:
            raise ModelError(503, "provider_unavailable", "Cline reports insufficient credits for this model.")
        if response.status_code == 400:
            raise ModelError(503, "provider_unavailable", f"{self.provider} rejected this request for the configured model.")
        response.raise_for_status()

    @staticmethod
    def _gemini_reply(result) -> AIMessage:
        candidate = next(iter(result.get("candidates", [])), {})
        text = "".join(part.get("text", "") for part in candidate.get("content", {}).get("parts", [])
                       if not part.get("thought")) if candidate.get("finishReason") == "STOP" else ""
        usage = result.get("usageMetadata") or {}
        input_tokens = usage.get("promptTokenCount")
        output_tokens = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
        if isinstance(input_tokens, int) and isinstance(usage.get("totalTokenCount"), int):
            output_tokens = max(output_tokens, usage["totalTokenCount"] - input_tokens)
        return _with_usage(text, input_tokens, output_tokens)

    @staticmethod
    def _claude_reply(result) -> AIMessage:
        text = "".join(block.get("text", "") for block in result.get("content", [])
                       if block.get("type") == "text") if result.get("stop_reason") == "end_turn" else ""
        usage = result.get("usage") or {}
        input_tokens = usage.get("input_tokens")
        return _with_usage(text, input_tokens, usage.get("output_tokens"))

    @staticmethod
    def _cline_reply(result) -> AIMessage:
        completion = result.get("data", result)
        choice = next(iter(completion.get("choices", [])), {})
        text = (choice.get("message", {}).get("content") or "") if choice.get("finish_reason") == "stop" else ""
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text.strip(), flags=re.DOTALL | re.IGNORECASE)
        usage = completion.get("usage") or {}
        prompt = usage.get("prompt_tokens")
        output = usage.get("completion_tokens")
        if type(prompt) is int and type(output) is int and type(usage.get("total_tokens")) is int:
            output = max(output, usage["total_tokens"] - prompt)
        return _with_usage(fenced[1] if fenced else text, prompt, output)


def _with_usage(text: str, input_tokens: int | None, output_tokens: int | None) -> AIMessage:
    if type(input_tokens) is int and input_tokens >= 0 and type(output_tokens) is int and output_tokens >= 0:
        return AIMessage(content=text, usage_metadata={
            "input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens,
        })
    return AIMessage(content=text)


def _claude_schema(schema: dict) -> dict:
    # These short output schemas use only basic shapes. Pydantic still enforces the omitted constraints.
    constraints = {"minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"}
    result = {key: value for key, value in schema.items() if key not in constraints}
    for key in ("properties", "$defs"):
        if key in result:
            result[key] = {name: _claude_schema(value) for name, value in result[key].items()}
    if "items" in result:
        result["items"] = _claude_schema(result["items"])
    if "anyOf" in result:
        result["anyOf"] = [_claude_schema(value) for value in result["anyOf"]]
    if result.get("type") == "object":
        result["additionalProperties"] = False
    return result
