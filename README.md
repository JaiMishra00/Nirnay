# Nirnay · Decision Room AI

Nirnay is an interactive management case simulator for students and instructors. Students take the role of a decision-maker, weigh conflicting stakeholder advice against case evidence, and see how their choices change the next round. Instructors can turn teaching material into playable cases and follow how their class works through them.

[![Watch the narrated Nirnay demo on YouTube](https://i.ytimg.com/vi/EXTYYq5sMK0/hqdefault.jpg)](https://youtu.be/EXTYYq5sMK0)

[Watch the narrated demo](https://youtu.be/EXTYYq5sMK0) · [Guided tutorial repository](https://github.com/JaiMishra00/Nirnay)

The guided walkthrough takes you through both the student Decision Room and the instructor's Case Studio using scripted responses. It runs entirely in the browser.

## What the MVP does

### Student Decision Room

| Feature | How it works |
| --- | --- |
| **Case Library** | Start or resume a published case. In the included case, *The Price of Growth*, you play the acting CEO of fictional automaker Valdoro Motors and make two rounds of decisions about expansion. |
| **Stakeholder boardroom** | Address a role such as Finance, Operations, Brand, or Strategy in a shared chat. Each response uses the stakeholder's perspective and cites eligible exhibits. Ask for a discussion to invite a second stakeholder to support or challenge the first response when the case evidence allows it. |
| **Evidence dossier** | Open cited exhibits to read the underlying facts and source references. Evidence becomes available as the case advances or a decision unlocks it. |
| **Decisions and consequences** | Pick a published option or write a strategy and confirm the suggested match. Add your rationale and commit. Case rules calculate outcomes. For example, adding a second shift raises the capacity index from 100 to 112 and cuts the waitlist from 12 to 8 weeks. |
| **Rewind and transcript** | Return to a round opening to try a different decision while preserving the choices made before that checkpoint. The activity log tracks attempts, and the downloadable Markdown transcript follows the completed timeline. |
| **Saved progress and private notes** | Sign in to resume simulations from the Case Library, or claim a guest simulation from the same browser and origin. Address a boardroom message to **Myself** to save a private note that survives rewinds. |

### Instructor tools

| Feature | How it works |
| --- | --- |
| **Case Studio** | Copy a curated case or upload a text-based PDF. Add a dilemma, learning objectives, and teaching notes, then generate an editable draft. Review evidence sources, stakeholder profiles, rounds, options, and consequence rules before previewing the student experience. |
| **Review and publishing** | Save a draft and return to it later. Approving a draft publishes an immutable version to the Case Library. Existing sessions stay on the version they started with. |
| **Classroom** | Share a class code so students can enroll, then assign a published case. The dashboard shows assignment starts and completions, decision counts, and rewinds. Student chat and private notes stay out of the dashboard. |

## Run locally

Install Python 3.13, [uv](https://docs.astral.sh/uv/), and Node.js 24. On Windows, run `Run-Nirnay.cmd` for the full app or `Run-Nirnay-Tutorial.cmd` for the guided walkthrough.

For manual setup from the repository root:

```sh
cd frontend
npm ci
npm run build
cd ../backend
uv sync --locked
uv run --locked python -m app.cases.seed decision_room.sqlite
uv run --locked python -m app.main
```

Open `http://127.0.0.1:8000`. FastAPI serves the frontend and API on the same loopback origin. The seed is safe to repeat. Fake-model mode is the default and requires no API key. If you previously enabled another provider, set `DECISION_ROOM_MODEL_MODE=fake` in your local `.env` for a keyless run.

For frontend development, keep the API running and run `npm run dev` from `frontend`. To build and preview just the guided walkthrough, use `npm run build:tutorial` and `npm run preview:tutorial` from the same directory.

## Configuration and hosting

- **Models.** [The environment template](.env.example) lists settings for fake mode, local Ollama, and hosted providers. For a hosted provider, configure its API key, input and output ceilings, rates, and a positive `DECISION_ROOM_MODEL_BUDGET_MICROUSD`. Store credentials in the ignored `.env`.
- **Local data.** SQLite stores application state and a separate SQLite file stores Studio checkpoints. The seed also loads local classroom case packages from `data/classroom-cases/`. Keep databases, source PDFs, and private case packages in the local workspace. Use a new version ID when revising a case already used in a session.
- **GitHub Pages.** Set **Settings → Pages → Source** to **GitHub Actions**. The [deployment workflow](.github/workflows/deploy-tutorial.yml) builds on pushes to `main` or when run manually and publishes only `frontend/dist-tutorial/`. Open the site from the successful deployment. The full app runs locally.

## Stack and verification

React, TypeScript, and Vite power the frontend. FastAPI and SQLite serve the local app. LangGraph coordinates model workflows and durable instructor review. BM25 retrieves eligible case evidence, and PyMuPDF extracts text and page references from PDFs.

Run `uv run --locked pytest -q` from `backend` in fake-model mode and `npm run build` from `frontend`.

[Architecture](docs/ARCHITECTURE.md) · [API contract](docs/API_CONTRACT.md) · [Test report](docs/TEST_REPORT.md) · [Demo script](docs/DEMO_SCRIPT.md)
