# Nirnay · Decision Room AI

Nirnay is a local management-case simulator. Students consult stakeholders, inspect released evidence, and make decisions with deterministic consequences. Professors can review and publish cases from a text PDF or a curated copy.

## Start the keyless demo

Install Python 3.13, uv, and Node.js 22.12 or later. On Windows, double-click `Run-Nirnay.cmd` and open the loopback URL it prints. For manual startup from the repository root in PowerShell, macOS, or Linux:

```sh
cd frontend
npm ci
npm run build
cd ../backend
uv sync --locked
uv run --locked python -m app.cases.seed decision_room.sqlite
uv run --locked python -m app.main
```

Open http://127.0.0.1:8000. FastAPI serves the built frontend and API on the same loopback origin. The seed command is safe to repeat. Fake-model mode is the default and requires no key. Set `DECISION_ROOM_MODEL_MODE=fake` in a local `.env` if you previously enabled paid mode.

For frontend development, keep the API running on port 8000 and run `npm run dev` from `frontend`. Open the loopback URL printed by Vite.

On Windows, double-click `Run-Nirnay-Tutorial.cmd` to open the guided dashboard demo. It requires Node.js and npm. Follow the highlighted controls through the student simulation and the professor’s review and publishing workflow.

To host the demo, run `npm ci` and `npm run build:tutorial` from `frontend`. Upload the contents of `frontend/dist-tutorial/` to a static host and share the directory URL. The demo works at a domain root or subpath, uses scripted data in memory, and requires no API key, backend, or account. It includes only the fictional Valdoro case.

Local classroom case packages in `data/classroom-cases/` appear in the Case Library after starting the Windows launcher or running the seed command. Keep the packages and source PDFs in the local workspace. The seed uses immutable case versions, so use a new version ID if you revise a package already used by a session.

## Try the two workflows

- **Student.** Create a student account and enter your professor’s class code if you have one. Start *The price of growth*. Type `@` to choose Finance, Operations, another stakeholder, or Myself. A message to Myself is saved in private notes. Open a cited exhibit, make a decision with a rationale, and review the consequences. Resume the same simulation from the Case Library. If you played as a guest, sign in and select **Save to my account** on the saved simulation in the same browser and origin. Open **Activity log** to see progress or rewind. The transcript follows the current timeline.
- **Professor.** Create a professor account on the trusted local machine. Share the code shown under **My class**. The dashboard shows each enrolled student's completion, decision counts, and attempts, including rewinds. Use Case Studio to prepare and publish a curated copy or a text PDF case. Reopen the draft URL after restarting the server to continue review.
- **Three learners.** Open the same loopback URL in three independent browser profiles. Start the curated case separately in each profile. Use actual profiles or distinct browsers, since tabs in one profile share browser storage.

## Configuration

Copy `.env.example` to `.env` only when overriding defaults. The default database is `backend/decision_room.sqlite`. Studio uses a separate SQLite checkpoint database next to it. For a custom data directory, set `DECISION_ROOM_DATA_DIRECTORY` to a writable path and seed the `decision_room.sqlite` file there.

The Windows launcher reuses its database on restart. If it previously created a separate database under `nirnay-port-<port>`, it keeps using that database when the standard port becomes available. Guest save links are stored per browser origin. Account-owned simulations can be resumed after signing in from another browser profile on the same machine.

### Run with Ollama

Start Ollama on `127.0.0.1:11434` and pull a local model, for example `ollama pull gemma4:e4b-it-qat`. In the repo's `.env`, set:

```dotenv
DECISION_ROOM_MODEL_MODE=ollama
DECISION_ROOM_OLLAMA_MODEL=gemma4:e4b-it-qat
DECISION_ROOM_MODEL_TIMEOUT_SECONDS=90
```

Restart Nirnay. Ollama mode uses the local API for chat, strategy interpretation, narration, and PDF drafting. It rejects remote model tags and aliases reported by Ollama. For local-only operation at the Ollama server level, set `OLLAMA_NO_CLOUD=1` before starting Ollama. The chat and drafting context sizes are configurable in `.env.example`. Keep both servers on loopback.

### Run with a hosted API key

In `.env`, set `DECISION_ROOM_MODEL_MODE` and fill in the matching API key:

| Provider | Mode | Key setting |
| --- | --- | --- |
| OpenAI | `openai` | `DECISION_ROOM_OPENAI_API_KEY` |
| Google Gemini | `gemini` | `DECISION_ROOM_GEMINI_API_KEY` |
| Anthropic Claude | `anthropic` | `DECISION_ROOM_ANTHROPIC_API_KEY` |
| Cline gateway | `cline` | `DECISION_ROOM_CLINE_API_KEY` |

Set a positive `DECISION_ROOM_MODEL_BUDGET_MICROUSD` and restart Nirnay. The template shows a model and separate rates for each hosted provider. When changing a model, update that provider’s input ceiling and rates to cover its full context and uncached charges. The server reserves the cost of that ceiling and the maximum output tokens before each call. Keep keys in the ignored `.env`. Use fake mode for routine verification.

Cline uses model IDs with a provider prefix, such as `openai/gpt-5.4-mini`. Nirnay verified that this route honors the request's output limit. For other Cline model IDs, Nirnay reserves against the full configured output ceiling. Update both Cline ceilings and the rates when changing its model. [Cline API model IDs](https://github.com/cline/cline/blob/main/docs/api/models.mdx)

## Run checks

```sh
cd backend
uv run --locked pytest -q
cd ../frontend
npm run build
```

See the [API contract](docs/API_CONTRACT.md), [architecture](docs/ARCHITECTURE.md), [test report](docs/TEST_REPORT.md), and [demo script](docs/DEMO_SCRIPT.md).
