from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from app.api.cases import router as cases_router
from app.api.sessions import router as sessions_router
from app.config import Settings
from app.storage.database import initialize_database


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[1] / "decision_room.sqlite"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    initialize_database(application.state.database_path)
    yield


def create_app(database_path: Path | None = None) -> FastAPI:
    application = FastAPI(title="Decision Room AI", lifespan=lifespan)
    application.state.settings = Settings()
    application.state.database_path = (
        database_path if database_path is not None
        else Path(getenv("DECISION_ROOM_DATABASE_PATH", str(DEFAULT_DATABASE_PATH)))
    )
    application.add_api_route("/api/health", health, methods=["GET"])
    application.include_router(cases_router, prefix="/api")
    application.include_router(sessions_router, prefix="/api")
    return application


def health() -> HealthResponse:
    return HealthResponse()


app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=app.state.settings.port, workers=1)
