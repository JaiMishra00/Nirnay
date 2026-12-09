from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read server settings from the environment or the repository's .env."""

    model_config = SettingsConfigDict(
        env_prefix="DECISION_ROOM_",
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: Annotated[int, Field(ge=1, le=65535)] = 8000
    model_mode: Literal["fake", "openai"] = "fake"
    openai_model: str = ""
    openai_api_key: SecretStr | None = None
    model_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 15
    model_max_output_tokens: Annotated[int, Field(ge=128, le=2048)] = 500
    data_directory: Path | None = None
    model_budget_microusd: Annotated[int, Field(ge=0)] = 0
    model_input_rate: Annotated[int, Field(ge=0)] = 0
    model_output_rate: Annotated[int, Field(ge=0)] = 0
    model_input_limit: Annotated[int, Field(ge=4096)] = 140_000
    model_provider_input_ceiling: Annotated[int, Field(ge=4096)] = 128_000
