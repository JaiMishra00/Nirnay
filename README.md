# Decision Room AI (Nirnay)

Decision Room AI is a local management-case simulator. Students consult stakeholders, make decisions, and review their effects. Professors will be able to prepare and publish cases in Case Studio.

## Run the Day 1 backend

Use Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/). From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
Set-Location backend
uv sync --locked
uv run --locked python -m app.main
```

Copying the template is optional because the defaults match it. Run the next command in another shell. It should return `{"status":"ok"}`.

```powershell
curl.exe --fail http://127.0.0.1:8000/api/health
```

The backend runs with one worker. Developer B can point the Vite `/api` proxy at `http://127.0.0.1:8000`. See the [API contract](docs/API_CONTRACT.md) for the response and [development plan](docs/DEVELOPMENT_PLAN.md) for the milestones. The [technical design](docs/TECHNICAL_DESIGN.md) defines the prototype requirements.

## Run the smoke tests

```powershell
Set-Location backend
uv run --locked pytest
```

The tests exercise the health route, settings, mocked OpenAI structured output, BM25, SQLite checkpoint recovery, and PDF text extraction. They use a temporary database and require no API key.
