from threading import BoundedSemaphore

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.models.schemas import ModelAttempt, ModelError, ModelReply, ReplyInput, invalid_reply


class OllamaModel:
    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        self.slot = BoundedSemaphore(1)

    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply:
        return self._generate(ModelReply, input_.messages, attempt)

    def structured[T: BaseModel](self, output: type[T], system: str, data: str, attempt: ModelAttempt) -> T:
        return self._generate(output, (("system", system), ("user", data)), attempt)

    def _generate[T: BaseModel](self, output: type[T], messages: tuple[tuple[str, str], ...], attempt: ModelAttempt) -> T:
        drafting = attempt.scope_type == "draft"
        model = self.settings.ollama_model.strip()
        if not model or model.lower().endswith((":cloud", "-cloud")):
            raise ModelError(503, "local_model_required", "Configure a locally installed Ollama model.")
        if not self.slot.acquire(timeout=2):
            raise ModelError(503, "ollama_busy", "The local model is finishing another request. Try again shortly.")
        try:
            with httpx.Client(base_url="http://127.0.0.1:11434", transport=self.transport, trust_env=False,
                              timeout=self.settings.model_timeout_seconds) as client:
                metadata = client.post("/api/show", json={"model": model})
                if metadata.status_code == 404:
                    raise ModelError(503, "ollama_model_missing", "Pull the configured model in Ollama and try again.")
                metadata.raise_for_status()
                info = metadata.json()
                if info.get("remote_host") or info.get("remote_model"):
                    raise ModelError(503, "local_model_required", "Configure a locally installed Ollama model.")
                response = client.post("/api/chat", json={
                    "model": model,
                    "messages": [{"role": "user" if role == "human" else role, "content": text} for role, text in messages],
                    "stream": False,
                    "think": False,
                    "format": output.model_json_schema(by_alias=True),
                    "options": {
                        "temperature": 0,
                        "num_ctx": self.settings.ollama_draft_context if drafting else self.settings.ollama_chat_context,
                        "num_predict": self.settings.ollama_draft_output_tokens if drafting else self.settings.model_max_output_tokens,
                    },
                })
                if response.status_code == 404:
                    raise ModelError(503, "ollama_model_missing", "Pull the configured model in Ollama and try again.")
                response.raise_for_status()
            result = response.json()
            if result.get("done_reason") == "length":
                raise invalid_reply()
            return output.model_validate_json(result["message"]["content"])
        except httpx.TimeoutException:
            raise ModelError(503, "provider_timeout", "The local model timed out.") from None
        except httpx.HTTPError:
            raise ModelError(503, "ollama_unavailable", "Start Ollama on this machine and try again.") from None
        except (ValueError, ValidationError, KeyError, TypeError, AttributeError):
            raise invalid_reply() from None
        finally:
            self.slot.release()
