# Decision Log

## A1.2 Python and local API

Use Python 3.13 and uv. The project manifest declares direct dependencies and the lockfile pins the full resolved set. Use one Uvicorn worker on IPv4 loopback port 8000. A minimal health response lets the frontend check that the server answers before any persistence or model work exists.

## A1.3 Provider and dependency checks

Use the OpenAI LangChain integration as the initial provider candidate. The smoke test uses a placeholder credential and in-process HTTP transport to exercise the real SDK's structured-output parsing without external requests. The running app accepts fake mode only at this milestone. Real provider setup and a model identifier belong to the model adapter task. A paid check requires the spend guard.

The smoke tests run local BM25, extract text from a generated one-page PDF, and resume a LangGraph workflow after closing and reopening the asynchronous SQLite saver. Exact dependency versions are recorded in the lockfile.

### Verification on 5 December 2026

Windows with Python 3.13.5 and uv 0.13.13. The lock resolved FastAPI 0.165.1, LangChain 1.5.2, LangChain OpenAI 1.8.7, LangGraph 1.2.25, LangGraph SQLite checkpointer 3.1.3, PyMuPDF 2.2, and rank-bm25 0.2.2.

All six smoke tests passed. A separate Uvicorn process bound to `127.0.0.1:8000` and returned HTTP 200 with the documented health payload. The route appeared in the generated OpenAPI schema. The LangChain Community package emitted a maintenance deprecation warning. The test uses its BM25 wrapper as specified in the technical design.

The paid-provider smoke test and the second-device run are pending.
