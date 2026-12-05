import json
from pathlib import Path
from typing import Literal, TypedDict

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel

from app.config import Settings
from app.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_read_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECISION_ROOM_PORT", "8123")
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")

    settings = Settings(_env_file=None)

    assert settings.port == 8123
    assert settings.model_mode == "fake"


class ProviderReply(BaseModel):
    status: Literal["grounded"]
    reply: str


def test_structured_output_with_mock_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    payload = {"status": "grounded", "reply": "Capacity is capped."}

    def fake_completion(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"

        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": "smoke-test",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": json.dumps(payload)},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(fake_completion)) as client:
        model = ChatOpenAI(
            model="smoke-test",
            api_key="mock-placeholder",
            base_url="https://mock.invalid/v1",
            http_client=client,
            max_retries=0,
            use_responses_api=False,
        )
        result = model.with_structured_output(ProviderReply, method="json_schema").invoke(
            "Summarize the capacity constraint."
        )

    assert result == ProviderReply.model_validate(payload)


def test_bm25_query() -> None:
    capacity = Document(page_content="production capacity limits", metadata={"id": "capacity"})
    documents = [
        capacity,
        Document(page_content="brand exclusivity strategy"),
        Document(page_content="quarterly financing costs"),
    ]
    retriever = BM25Retriever.from_documents(documents, k=1)

    assert retriever.invoke("capacity") == [capacity]


class ReviewState(TypedDict, total=False):
    draft_id: str
    approved_revision: int


def await_review(state: ReviewState) -> ReviewState:
    revision = interrupt({"draft_id": state["draft_id"]})
    return {"approved_revision": revision}


@pytest.mark.asyncio
async def test_sqlite_resume_after_reopening_saver(tmp_path: Path) -> None:
    workflow = StateGraph(ReviewState)
    workflow.add_node("review", await_review)
    workflow.add_edge(START, "review")
    workflow.add_edge("review", END)

    database = str(tmp_path / "execution.sqlite")
    config: RunnableConfig = {"configurable": {"thread_id": "draft-review-test"}}

    async with AsyncSqliteSaver.from_conn_string(database) as saver:
        graph = workflow.compile(checkpointer=saver)
        paused = await graph.ainvoke({"draft_id": "draft-1"}, config)
        assert paused["__interrupt__"][0].value == {"draft_id": "draft-1"}

    async with AsyncSqliteSaver.from_conn_string(database) as saver:
        reopened_graph = workflow.compile(checkpointer=saver)
        result = await reopened_graph.ainvoke(Command(resume=3), config)
        final_state = await reopened_graph.aget_state(config)

    assert result == {"draft_id": "draft-1", "approved_revision": 3}
    assert final_state.next == ()


def test_pdf_text_extraction() -> None:
    with pymupdf.open() as source:
        source.new_page().insert_text((72, 72), "Production capacity")
        pdf = source.tobytes()

    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        assert document.page_count == 1
        assert document[0].get_text().strip() == "Production capacity"
