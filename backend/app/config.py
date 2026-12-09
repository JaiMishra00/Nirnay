from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


ModelMode = Literal["fake", "openai", "gemini", "anthropic", "cline", "ollama"]
Rate = Annotated[int, Field(ge=0)]
InputCeiling = Annotated[int, Field(ge=4096)]


class Settings(BaseSettings):
    """Read server settings from the environment or the repository's .env."""

    model_config = SettingsConfigDict(
        env_prefix="DECISION_ROOM_",
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: Annotated[int, Field(ge=1, le=65535)] = 8000
    model_mode: ModelMode = "fake"
    ollama_model: str = "gemma4:e4b-it-qat"
    ollama_chat_context: Annotated[int, Field(ge=4096, le=65536)] = 4096
    ollama_draft_context: Annotated[int, Field(ge=8192, le=65536)] = 32768
    ollama_draft_output_tokens: Annotated[int, Field(ge=2048, le=8192)] = 4096
    openai_model: str = ""
    openai_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_api_key: SecretStr | None = None
    gemini_input_rate: Rate = 0
    gemini_output_rate: Rate = 0
    gemini_provider_input_ceiling: InputCeiling = 1_048_576
    anthropic_model: str = "claude-haiku-5-5"
    anthropic_api_key: SecretStr | None = None
    anthropic_input_rate: Rate = 0
    anthropic_output_rate: Rate = 0
    anthropic_provider_input_ceiling: InputCeiling = 1_048_576
    cline_model: str = "openai/gpt-5.4-mini"
    cline_api_key: SecretStr | None = None
    cline_input_rate: Rate = 0
    cline_output_rate: Rate = 0
    cline_provider_input_ceiling: InputCeiling = 400_000
    cline_provider_output_ceiling: Annotated[int, Field(ge=8192)] = 128_000
    hosted_draft_output_tokens: Annotated[int, Field(ge=2048, le=8192)] = 4096
    model_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 15
    model_max_output_tokens: Annotated[int, Field(ge=128, le=2048)] = 500
    data_directory: Path | None = None
    model_budget_microusd: Annotated[int, Field(ge=0)] = 0
    model_input_rate: Rate = 0
    model_output_rate: Rate = 0
    model_input_limit: Annotated[int, Field(ge=4096)] = 140_000
    model_provider_input_ceiling: InputCeiling = 128_000

    def spend_settings(self) -> "Settings":
        if self.model_mode in {"gemini", "anthropic", "cline"}:
            return self.model_copy(update={
                name: getattr(self, f"{self.model_mode}_{name.removeprefix('model_')}")
                for name in ("model_input_rate", "model_output_rate", "model_provider_input_ceiling")
            })
        return self
