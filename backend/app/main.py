from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.api.accounts import current_account, router as accounts_router
from app.api.cases import router as cases_router
from app.api.decisions import router as decisions_router
from app.api.drafts import router as drafts_router
from app.api.messages import router as messages_router
from app.api.rewind import router as rewind_router
from app.api.sessions import router as sessions_router
from app.api.transcripts import router as transcripts_router
from app.cases.pdf_parser import MAX_PDF_BYTES
from app.config import ModelMode, Settings
from app.models.cloud import HostedModel
from app.models.fake import FakeReplyModel
from app.models.ollama import OllamaModel
from app.models.operations import ProviderOperations, UnavailableReplyModel, unavailable_model
from app.models.provider import OpenAIReplyModel, SpendGuard
from app.models.schemas import ReplyModel
from app.models.usage import SQLiteSpendGuard
from app.storage.commands import reconcile_interrupted_commands
from app.storage.database import connect, initialize_database, write_transaction
from app.workflows.decision import DecisionNarrator
from app.workflows.studio import fake_studio_model


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[1] / "decision_room.sqlite"
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ModelStatusResponse(BaseModel):
    mode: ModelMode


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.database_path.parent.mkdir(parents=True, exist_ok=True)
    initialize_database(application.state.database_path)
    with connect(application.state.database_path) as connection, write_transaction(connection):
        reconcile_interrupted_commands(connection)
    yield


def create_app(
    database_path: Path | None = None, *, reply_model: ReplyModel | None = None,
    spend_guard: SpendGuard | None = None, decision_narrator: DecisionNarrator | None = None,
) -> FastAPI:
    application = FastAPI(title="Decision Room AI", lifespan=lifespan, max_body_size=MAX_PDF_BYTES + 128_000)
    settings = Settings()
    application.state.settings = settings
    application.state.studio_model = fake_studio_model
    application.state.decision_narrator = decision_narrator
    default_database = (
        settings.data_directory / "decision_room.sqlite" if settings.data_directory else DEFAULT_DATABASE_PATH
    )
    application.state.database_path = database_path or Path(getenv("DECISION_ROOM_DATABASE_PATH", str(default_database)))
    if settings.model_mode == "openai":
        guard = spend_guard or SQLiteSpendGuard(application.state.database_path, settings)
        if not (settings.openai_model.strip() and settings.openai_api_key and settings.openai_api_key.get_secret_value()):
            application.state.reply_model = UnavailableReplyModel()
            application.state.studio_model = unavailable_model
            application.state.strategy_interpreter = unavailable_model
        else:
            model = OpenAIReplyModel(settings, guard)
            operations = ProviderOperations(model)
            application.state.reply_model = model
            application.state.studio_model = operations.draft
            application.state.strategy_interpreter = operations.interpret
            application.state.decision_narrator = decision_narrator or operations.narrate
    elif settings.model_mode in {"ollama", "gemini", "anthropic", "cline"}:
        if settings.model_mode == "ollama":
            model = OllamaModel(settings)
        else:
            guard = spend_guard or SQLiteSpendGuard(application.state.database_path, settings.spend_settings())
            model = HostedModel(settings, guard)
        operations = ProviderOperations(model)
        application.state.reply_model = model
        application.state.studio_model = operations.draft
        application.state.strategy_interpreter = operations.interpret
        application.state.decision_narrator = decision_narrator or operations.narrate
    else:
        application.state.reply_model = reply_model if reply_model is not None else FakeReplyModel(record_calls=False)
    application.add_api_route("/api/health", health, methods=["GET"])
    application.include_router(accounts_router, prefix="/api")
    application.include_router(cases_router, prefix="/api")
    application.include_router(sessions_router, prefix="/api")
    application.include_router(messages_router, prefix="/api")
    application.include_router(decisions_router, prefix="/api")
    application.include_router(transcripts_router, prefix="/api")
    application.include_router(rewind_router, prefix="/api")
    application.include_router(drafts_router, prefix="/api")

    @application.middleware("http")
    async def private_drafts(request: Request, call_next):
        path = request.url.path.rstrip("/")
        if path == "/api/drafts" or path.startswith("/api/drafts/"):
            def draft_access():
                with connect(application.state.database_path) as connection:
                    account = current_account(request, connection)
                    configured = connection.execute("SELECT 1 FROM classroom_accounts WHERE role = 'professor' LIMIT 1").fetchone()
                    if (account and account.role != "professor") or (not account and configured):
                        return 403
                    request.state.draft_owner_id = account.id if account else None
                    if path != "/api/drafts":
                        draft_id = path.split("/")[3]
                        owner = connection.execute("SELECT account_id FROM draft_owners WHERE draft_id = ?", (draft_id,)).fetchone()
                        if owner and owner["account_id"] != request.state.draft_owner_id:
                            return 404
                    return None

            denied = await run_in_threadpool(draft_access)
            if denied:
                detail = {"code": "professor_required", "message": "Sign in as a professor to use Case Studio."} if denied == 403 else {
                    "code": "draft_not_found", "message": "This draft could not be found.",
                }
                return JSONResponse({"detail": detail}, status_code=denied, headers={"Cache-Control": "no-store"})
            if path == "/api/drafts" and request.method == "POST":
                length = request.headers.get("content-length", "")
                if length.isdecimal() and int(length) > MAX_PDF_BYTES + 128_000:
                    return JSONResponse({"detail": {"code": "pdf_too_large", "message": "Choose a PDF up to 10 MB."}},
                                        status_code=413, headers={"Cache-Control": "no-store"})
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        response = await call_next(request)
        if path == "/api/account" or path.startswith("/api/account/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def redact_account_validation(request: Request, error: RequestValidationError):
        if request.url.path.startswith("/api/account/"):
            return JSONResponse({"detail": {"code": "invalid_account_details", "message": "Check the account form and try again."}}, status_code=422)
        return await request_validation_exception_handler(request, error)

    @application.get("/api/model-status")
    def model_status() -> ModelStatusResponse:
        return ModelStatusResponse(mode=settings.model_mode)

    if (FRONTEND_DIST / "index.html").is_file():
        application.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @application.get("/", include_in_schema=False)
        @application.get("/room", include_in_schema=False)
        @application.get("/studio", include_in_schema=False)
        @application.get("/classroom", include_in_schema=False)
        @application.get("/tutorial", include_in_schema=False)
        def serve_frontend():
            return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-store"})

    return application


def health() -> HealthResponse:
    return HealthResponse()


app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=app.state.settings.port, workers=1)
