from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from app.api.cases import router as cases_router
from app.api.decisions import router as decisions_router
from app.api.messages import router as messages_router
from app.api.sessions import router as sessions_router
from app.config import Settings
from app.models.fake import FakeReplyModel
from app.models.provider import OpenAIReplyModel, SpendGuard
from app.models.schemas import ReplyModel
from app.storage.database import initialize_database
from app.workflows.decision import DecisionNarrator


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[1] / "decision_room.sqlite"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ModelStatusResponse(BaseModel):
    mode: Literal["fake", "openai"]


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    initialize_database(application.state.database_path)
    yield


def create_app(
    database_path: Path | None = None, *, reply_model: ReplyModel | None = None,
    spend_guard: SpendGuard | None = None, decision_narrator: DecisionNarrator | None = None,
) -> FastAPI:
    application = FastAPI(title="Decision Room AI", lifespan=lifespan)
    settings = Settings()
    application.state.settings = settings
    application.state.decision_narrator = decision_narrator
    if settings.model_mode == "openai":
        if spend_guard is None:
            raise RuntimeError("OpenAI mode requires an enforced spend guard.")
        application.state.reply_model = OpenAIReplyModel(settings, spend_guard)
    else:
        application.state.reply_model = reply_model if reply_model is not None else FakeReplyModel(record_calls=False)
    application.state.database_path = (
        database_path if database_path is not None
        else Path(getenv("DECISION_ROOM_DATABASE_PATH", str(DEFAULT_DATABASE_PATH)))
    )
    application.add_api_route("/api/health", health, methods=["GET"])
    application.include_router(cases_router, prefix="/api")
    application.include_router(sessions_router, prefix="/api")
    application.include_router(messages_router, prefix="/api")
    application.include_router(decisions_router, prefix="/api")

    @application.get("/api/model-status")
    def model_status() -> ModelStatusResponse:
        return ModelStatusResponse(mode=settings.model_mode)

    return application


def health() -> HealthResponse:
    return HealthResponse()


app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=app.state.settings.port, workers=1)
