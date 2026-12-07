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
