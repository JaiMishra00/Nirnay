# Nirnay · Decision Room AI

Nirnay is a local management-case simulator. Students consult stakeholders, inspect released evidence, and make decisions with deterministic consequences. Professors can review and publish cases from a text PDF or a curated copy.

## Start the keyless demo

Install Python 3.13, uv, and Node.js 22.12 or later. From the repository root in PowerShell, macOS, or Linux:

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

## Try the two workflows

- **Student.** Start *The price of growth*. Ask Finance and Operations about the second shift. Open a cited exhibit, make a decision with a rationale, and review the consequences. Try a free-text strategy and confirm its suggested published option. After both rounds, download the Markdown transcript. Rewind to round one or two to play a different path.
- **Professor.** Open Case Studio and choose a curated copy or upload a cleared text-based PDF. Supply a decision dilemma and at least one learning objective. Save intake, generate a reviewable draft, edit the facts, personas, choices, or rules, then save and approve. The case appears in the Case Library. Reopen the draft URL after restarting the server to continue review.
- **Three learners.** Open the same loopback URL in three independent browser profiles. Start the curated case separately in each profile. Use actual profiles or distinct browsers, since tabs in one profile share browser storage.

## Configuration

Copy `.env.example` to `.env` only when overriding defaults. The default database is `backend/decision_room.sqlite`. Studio uses a separate SQLite checkpoint database next to it. For a custom data directory, set `DECISION_ROOM_DATA_DIRECTORY` to a writable path and seed the `decision_room.sqlite` file there.

Paid configuration requires a server-side model name, API key, hard ceiling in microdollars, and input/output rates in microdollars per million tokens. Set the provider input ceiling to at least the selected model’s documented maximum accepted input size. The server reserves the cost of the full configured input ceiling and the maximum output tokens before each call. Set the rates to cover full, uncached provider charges for that model. Credentials and local data belong in ignored files. Use fake mode for routine verification and demos.

## Run checks

```sh
cd backend
uv run --locked pytest -q
cd ../frontend
npm run build
```

See the [API contract](docs/API_CONTRACT.md), [architecture](docs/ARCHITECTURE.md), [test report](docs/TEST_REPORT.md), and [demo script](docs/DEMO_SCRIPT.md).
