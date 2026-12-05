# Decision Room AI — Seven-day collaborative development plan

**Project:** PromptEd 2026 competition prototype  
**Team:** Developer A and Developer B  
**Schedule:** 4–10 December 2026 (shift dates if needed)  
**Planning assumption:** 4–6 hours per person per day; approximately 70 combined person-hours at five hours each.  
**Technical source of truth:** `docs/TECHNICAL_DESIGN.md` (copy of the supplied `TECHNICAL_DESIGN(1).md`). This plan replaces its ten-day *schedule*, not its functional requirements or acceptance gates.

## 1. How to use this plan

Both developers are beginners and use coding agents for implementation. The goal is a working product **and** an understanding of its architecture, files, important functions, data flow, and Git collaboration. Do not generate the entire product in one agent task. Do not study entire frameworks before starting. Learn each concept when it becomes relevant to the feature.

Each of the 42 numbered subtasks is one GitHub Issue and one bounded implementation assignment. Small tasks can share a feature branch if they belong to the same owner and are reviewed separately as meaningful commits; use separate branches for independently mergeable work. A checkbox means the owner has run the verification, the other developer has reviewed the change, and the change has been merged, not merely that the agent generated code. GitHub Issues should be the live tracker; the checkboxes here are an offline reference. Use a task's ID in the issue title, branch, commit or PR description.

**Definition of done for every subtask:** understand the proposed files and inputs/outputs → approve the agent's plan → implement only the task → inspect diffs → run tests and manually exercise the feature where applicable → commit → push → open PR → peer review → merge → verify on current `main`. Record actual test results, unresolved limitations, and decisions. Never manufacture commits or test results for appearances.

### Scope to preserve

- One polished curated case, *The price of growth*: luxury automaker, four distinct stakeholders (Finance, Operations, Brand, Strategy), two ordered decision rounds.
- Three-pane student room, Case Library, shared named-sender chat, released evidence, deterministic decision effects, free-text option mapping with confirmation, round-opening rewind, Markdown transcript without grading.
- Professor Case Studio: curated copy or supported text PDF, teaching notes, learning objectives, dilemma, AI-generated editable draft, review and immutable publication.
- Three isolated student browser profiles on one trusted localhost machine; no remote student access or account system. Each developer has their own local development environment.
- React/TypeScript/Vite; Python/FastAPI/Pydantic; LangGraph and LangChain; SQLite for domain data and a separate SQLite execution checkpointer; PyMuPDF; local BM25; one model provider and fake-model mode.
- No OCR, embeddings/vector database, streaming, autonomous stakeholder debates, multiplayer/classroom dashboard, grading, public hosting or marketplace.

The earlier product ideation document included two curated cases and rubric feedback. The latest implementation specification takes precedence: one curated case and no automated grading. Do not quietly add features or drop acceptance requirements.

### Rotation and milestones

| Day | Developer A | Developer B | Integrated milestone | Suggested tag |
| --- | --- | --- | --- | --- |
| 1 · Dec 4 | Repository, backend, dependency checks | Git, frontend, API connection | Both devices run UI and API | `day-1-foundation` |
| 2 · Dec 5 | Case content, library and student UI | Schemas, database, session APIs | Start seeded case | `day-2-playable-room` |
| 3 · Dec 6 | AI adapter, retrieval, chat graph | Chat UI, integration and backend tests | Grounded boardroom chat | `day-3-intelligent-boardroom` |
| 4 · Dec 7 | Decision UI, results and backend transcript | Rules, decision graph and interpretation | Complete two rounds | `day-4-complete-simulation` |
| 5 · Dec 8 | Branching, rewind API and UI | PDF, draft workflow and intake UI | Rewind and generate draft | `day-5-rewind-and-authoring` |
| 6 · Dec 9 | Review UI, draft editing and integration | Persistent approval, consistency, budgets | Complete teacher flow and safeguards | `day-6-feature-complete` |
| 7 · Dec 10 | System tests, documentation, clean setup | UI tests, playtest and demo | Verified release | `v1.0.0-competition` |

Both work across the stack, not in fixed frontend/backend roles. The daily teach-back and independent peer tests are essential. The tags are suggested checkpoints, not promises: tag only verified milestones; use `rc` or an honest partial milestone if incomplete.

## 2. Working from separate devices

Use individual GitHub identities and individual coding-agent accounts; do not share OpenAI account credentials. Clone the same repository independently. Your local files, agent sessions, API keys and databases are not automatically synchronized. GitHub `main` and committed documentation are the shared project memory. Localhost on one laptop is not accessible from the other laptop by default; each developer runs their own instance.

1. A initializes the repo and invites B. Begin private if case rights or credentials are not settled; check competition submission requirements before changing visibility.
2. Both configure their own Git author name/email and authentication. Use one agent session per task, with a checked-out feature branch and explicit file boundaries.
3. Record Issues, dependencies and PRs in GitHub. Before parallel work, agree on interface shapes and file ownership. Use mock DTOs while waiting for backend APIs, not competing implementations.
4. No direct pushes to `main` after bootstrap. Enable PR review/branch protection if available. Do not permit agents to autonomously commit, merge, push or modify unrelated files. Do not force-push shared branches.
5. Keep `.env`, API keys, SQLite databases and WAL/SHM files, `.venv`, `node_modules`, builds, caches and private PDFs out of Git. Commit environment templates, lockfiles, cleared fixtures and reproducible setup commands.
6. Do not run paid provider tests until a hard spend ceiling and accounting are implemented; fake-model tests first. If the paid smoke test is needed earlier, bring forward the minimum budget wrapper from B6.3 as a reviewed prerequisite, or defer the paid run. Never bypass budget controls.

### Shared file ownership / handoffs

The owner below is the designated editor during that window. Other developers may read or propose a change in the Issue. Any additional shared file must be explicitly assigned before an agent edits it.

| Shared area | Editor and timing | Coordination rule |
| --- | --- | --- |
| Root docs, `.gitignore`, `AGENTS.md` | A1.1; A7.2 final docs | B submits suggestions, daily logs use separate filenames |
| Backend dependencies and config | A1.2–A1.3 | Later additions need a reviewed, separate dependency change |
| Frontend dependencies, app shell and Vite config | B1.2–B1.3 | Later route registrations assigned to current frontend owner |
| `docs/API_CONTRACT.md` | A1.1 initial, B2.1–B2.2 baseline; daily designated backend API owner | On Days 5/6 agree a single editor for cross-feature changes (B); A proposes diffs in Issues |
| Pydantic schemas, DB schema, base repositories | B2.1–B2.3 | Build full baseline records and typed storage boundaries; coordinate later migrations; A owns branch-specific storage Day 5, B owns draft-specific storage |
| Frontend API client, session DTO and state | B1.3, A2.3, B3.2, A4.2, A5.3, A6.3 | One daily owner for shared client/types; B5.3 owns only Studio-specific files |
| Chat UI and evidence components | A2.3 then B3.1–B3.2 | A only works on backend on Day 3 |
| Decision/results/transcript | A4.1–A4.3; B owns rule/decision backend | A updates transcript for branch lineage on Day 5 |
| Checkpoints and lineage | B2.3 baseline, B4.2 round openings, A5.1–A5.2 rewind | Agree storage method signatures before branching work |
| Studio workflow / draft persistence | B5.2 then B6.1 | A6.2 uses separate edit/validation module; B owns workflow/publish path |
| Command handling, model adapter and budget | A3.1 adapter, B6.2–B6.3 final safeguards | Integrate early interface hooks; B is sole cross-cutting editor during final retrofit |
| `docs/daily/` | Each owns `day-N-A.md` or `day-N-B.md` | No concurrent edits to the same log |

Merge prerequisite changes before dependent ones. If both agents need the same file, stop one task and agree on a single editor; the other works on tests or a separate component. Never resolve a conflict by blindly selecting one entire file.

## 3. Repository structure (progressively created)

The exact names are proposed conventions, not mandated by the technical spec. Adapt to the actual scaffolding if necessary, record the mapping in the task Issue, and do not create empty modules merely to match this tree. All paths below are relative to repo root.

```text
decision-room-ai/
├── AGENTS.md                      # permanent coding-agent instructions
├── README.md                      # reproducible setup and usage
├── .gitignore                     # excludes secrets and generated files
├── .env.example                   # configuration names, no secrets
├── docs/
│   ├── PRODUCT_DESIGN.md          # optional converted product brief
│   ├── TECHNICAL_DESIGN.md        # supplied implementation specification
│   ├── DEVELOPMENT_PLAN.md        # this document
│   ├── API_CONTRACT.md            # API payloads and ownership
│   ├── ARCHITECTURE.md            # actual system and data flow
│   ├── DECISIONS.md               # why choices were made
│   ├── PROGRESS.md                # optional milestone snapshot; Issues track live state
│   └── daily/                     # separate A/B learning logs
├── frontend/
│   ├── package.json               # JS dependencies and scripts
│   ├── vite.config.ts             # development server and proxy
│   └── src/
│       ├── main.tsx               # React entry point
│       ├── App.tsx                # root shell / navigation
│       ├── pages/                 # screens
│       ├── components/            # reusable UI
│       ├── api/                   # requests to backend
│       └── types/                 # TypeScript data contracts
└── backend/
    ├── pyproject.toml             # Python project and dependencies
    ├── app/
    │   ├── main.py                # FastAPI entry point
    │   ├── config.py              # server-side configuration
    │   ├── api/                   # HTTP routes
    │   ├── storage/               # SQLite operations
    │   ├── cases/                 # case data, drafts, validation and publication
    │   ├── models/                # provider, fake model, usage accounting
    │   ├── retrieval/             # permission filtering and BM25
    │   ├── simulation/            # rules, sessions, branches, transcripts
    │   └── workflows/             # LangGraph workflows
    ├── fixtures/                  # cleared curated case data
    └── tests/                     # verification of behavior
```

Commit actual dependency lockfiles, generated OpenAPI artifacts only if agreed, and test configurations as they become necessary.

## 4. Daily execution plan — all 42 subtasks

### Day 1 — Foundation (4 December)

**Starting state:** no application repo required. **Goal:** both devices run the frontend and backend and the browser calls `/api/health` successfully.

**Concepts to understand:** repository, local clone vs GitHub, dependency manifest vs lockfile, environment variable, entry point, HTTP request/JSON response, Vite proxy, model structured output, minimal graph interrupt/resume. No full framework courses.

#### Developer A — repository and backend

Suggested branch after bootstrap: `a/day-1-backend-foundation`.

- [ ] **A1.1 — Repository initialization**
  - Create repo, invite B, add technical specification and this plan, `.gitignore`, `AGENTS.md`, initial `README.md`, `docs/DECISIONS.md`, and initial `docs/API_CONTRACT.md` (health endpoint first). Bootstrap `main` before B clones.
  - Files: root `AGENTS.md` (agent rules), `.gitignore` (exclusions), `README.md` (project overview), `docs/TECHNICAL_DESIGN.md` (requirements), `docs/DEVELOPMENT_PLAN.md` (task map), `docs/API_CONTRACT.md` (interface agreement), `docs/DECISIONS.md` (record of choices).
  - Depends on: nothing. Verify B has access and can see the committed documents; ensure no secret or unlicensed case material is included.
- [ ] **A1.2 — Backend foundation**
  - Scaffold Python project, virtual environment instructions, FastAPI app, config loader, `GET /api/health`, basic smoke test and local bind to `127.0.0.1`. Choose reproducible dependency management and lock versions.
  - Files: `backend/pyproject.toml` (dependencies/settings), corresponding lockfile (exact versions), `backend/app/main.py` (API app), `backend/app/config.py` (server configuration), `.env.example` (safe template), `backend/tests/test_smoke.py` (health check).
  - Depends on A1.1. Verify server starts, `/api/health` returns agreed JSON and test passes.
- [ ] **A1.3 — AI dependency smoke tests**
  - Resolve compatible LangGraph, LangChain, model integration, SQLite saver and PyMuPDF dependencies. Verify a structured response using a fake/test provider, a BM25 query, and SQLite interrupt/resume including reopening the saver. Record provider configuration and dependency versions. Paid smoke only under approved budget guard (otherwise defer).
  - Files: `backend/pyproject.toml` and lockfile (resolved dependencies), `backend/tests/test_smoke.py` (small independent checks), A-owned `backend/app/config.py` (configuration).
  - Depends on A1.2. Verify tests run on both environments without a key; record any paid-provider validation not yet done.

#### Developer B — Git and frontend

Suggested branch: `b/day-1-frontend-foundation`.

- [ ] **B1.1 — Clone and local Git setup**
  - Configure personal Git identity, authenticate, clone, inspect `main`, create feature branch. Practice `status`, `diff`, commit and push through a meaningful task, not empty/artificial commits.
  - Files: local Git configuration (not committed), `docs/daily/day-1-B.md` (setup observations if needed).
  - Depends on A1.1. Verify `git remote -v`, current branch, Git author identity and ability to push own branch.
- [ ] **B1.2 — Frontend foundation**
  - Scaffold React + TypeScript + Vite, root app shell/navigation and basic styling. Lock dependencies. Do not build all future screens.
  - Files: `frontend/package.json` (scripts/dependencies), lockfile (exact versions), `frontend/src/main.tsx` (entry point), `frontend/src/App.tsx` (root shell), `frontend/src/styles.css` (styles), generated Vite/TypeScript config (build settings).
  - Depends on B1.1. Verify dev server and production build start/succeed.
- [ ] **B1.3 — Frontend-backend connection**
  - Configure Vite `/api` proxy, common request client and small health indicator with loading/error states. Use agreed contract while A develops API.
  - Files: `frontend/vite.config.ts` (proxy), `frontend/src/api/client.ts` (HTTP requests), `frontend/src/App.tsx` (health UI).
  - Depends on B1.2 and A1.2 contract; integration requires actual backend. Verify healthy response, then stop backend and see useful error, restart and recover.

**Merge order:** bootstrap A1.1 → A1.2/A1.3 and B1.2/B1.3 in parallel → merge backend PR before final health integration; both pull and run.

**Joint gate:** UI displays actual health response; both can start backend and frontend; fake structured output/BM25/checkpoint smoke tests pass. Both explain browser → Vite proxy → FastAPI → JSON → React. Learn Git clone, branch, stage, commit, push, pull, PR and review. Tag `day-1-foundation` only if verified.

---

### Day 2 — Case Library and first playable room (5 December)

**Starting state:** frontend/backend communicate. **Goal:** start a seeded case in a separate student session, see all three panes, and restore after refresh.

**Concepts:** JSON case fixture, schemas and validation, database table vs record, published case vs session, state vs event, DTO, session secret and checkpoint.

#### Developer A — case content and frontend

Branch: `a/day-2-case-experience`.

- [ ] **A2.1 — Curated case fixture**
  - Author *The price of growth* with a clear student role and dilemma, four conflicting personas, default stakeholder, approved evidence/source references, explicit release conditions, two rounds and options with typed deterministic rules. Separate sourced facts from hypothetical assumptions; use only cleared material. Start capacity index 100, waitlist 12 weeks; second shift increases capacity by 12 and reduces waitlist by 4, advances to Market response. Include another viable first-round option, second-round decisions, and a locked round-two fact. Both humans review content.
  - File: `backend/fixtures/price_of_growth.json` (canonical playable case, not executable logic).
  - Depends on agreed schema from B2.1; develop content in parallel using shared field contract. Verify fixture passes backend validation and no invented facts are labeled as real sources.
- [ ] **A2.2 — Case Library**
  - Create published case cards, case preview and start button with duplicate submission guard; separate entry to Case Studio (placeholder until later). No paid setup call.
  - Files: `frontend/src/pages/CaseLibrary.tsx` (screen), `frontend/src/api/cases.ts` (case APIs), `frontend/src/App.tsx` (navigation).
  - Depends on A2.1 sample and B2.2 endpoint contract. Verify card list and one-click start against mock then real API.
- [ ] **A2.3 — Decision Room layout and session integration**
  - Build top bar, left brief/current dilemma/released evidence, horizontal stakeholder cards above shared timeline, center-bottom composer placeholder, right action-results empty state and bottom bar. Use ivory/evergreen/serif reference style, keyboard focus and empty/loading/error states. Connect session view, store access secret in browser storage, send authorization header, restore session on reload. Implement placeholder controls without falsely claiming future features work.
  - Files: `frontend/src/pages/DecisionRoom.tsx` (page), `frontend/src/components/CaseBrief.tsx` (brief), `StakeholderCards.tsx` (roster), `BoardroomChat.tsx` (timeline), `ActionResults.tsx` (results), `frontend/src/api/sessions.ts` (session APIs), `frontend/src/api/client.ts` (auth support), `frontend/src/types/session.ts` (DTOs), `frontend/src/styles.css` (layout).
  - Depends on A2.2 and B2.2/B2.3. Verify room loads from actual server, refresh restores same session, and two browser profiles remain separate.

#### Developer B — schemas, database and sessions

Branch: `b/day-2-session-storage`.

- [ ] **B2.1 — Case schemas and database**
  - Define Pydantic data records from spec §4, validate fixture, initialize SQLite with WAL, busy timeout, foreign keys and uniqueness. Create baseline schema for case drafts/versions, sessions, branches, checkpoints, events, commands and model usage; implement seed and repository boundaries. Keep private teacher fields separate from public projection. Agree case and API contract with A before implementation.
  - Files: `backend/app/cases/schemas.py` (typed contracts), `backend/app/storage/database.py` (connections/transactions), `schema.sql` (tables), `repositories.py` (storage functions), `backend/app/cases/seed.py` (fixture import), `docs/API_CONTRACT.md` (agreed payloads), `backend/tests/test_cases.py` (validation/seed tests).
  - Depends on A1.2. Publish schema/example contract first, then integrate A2.1. Verify valid fixture seeds; invalid IDs/rules rejected; repeated seed safe.
- [ ] **B2.2 — Case and session API**
  - Implement `GET /api/cases`, `GET /api/cases/{versionId}`, `POST /api/sessions` and `GET /api/sessions/{id}`. Pin case version, issue high-entropy secret, store only hash, initialize branch/state/revision, return public student view. Define common authorization and view-projection helper. Create command/revision interfaces early for later mutation safeguards.
  - Files: `backend/app/api/cases.py` (case routes), `backend/app/api/sessions.py` (session routes), `backend/app/simulation/sessions.py` (session lifecycle), `backend/app/simulation/views.py` (student-safe projection), `backend/tests/test_sessions.py` (API behavior), `backend/app/main.py` (route registration).
  - Depends on B2.1 and valid fixture. Verify public endpoints omit private notes/locked facts; session creation returns agreed view; invalid secret denied.
- [ ] **B2.3 — Session isolation, reload and initial checkpoints**
  - Create initial round checkpoint with inclusive event cursor, ensure authorization on every existing session route, session view restoration after restart, independent sessions and pinned versions. Provide reusable authorization/branch interfaces for later features. No keys in URLs/logs/graph state.
  - Files: `backend/app/simulation/sessions.py`, `backend/app/simulation/checkpoints.py` (initial snapshot), `backend/app/storage/repositories.py`, `backend/tests/test_sessions.py` (isolation/restart).
  - Depends on B2.2. Verify two or three distinct sessions, cross-session secret rejected, refresh and process restart retain state; initial checkpoint has correct snapshot.

**Merge order:** B2.1 schema/interface agreement early → A2.1 fixture and B2.1 database integration → B2.2/B2.3 APIs → A2.2/A2.3 real API wiring. Split fixture and UI PRs to avoid circular dependency. Both can work against sample JSON before APIs merge.

**Joint gate:** start seeded case with no provider call; see four stakeholders and correct initial evidence; reload; verify locked fact and private notes absent. Both explain why case version and student session are separate, where state is stored, and what a checkpoint captures. Learn Issues, diff reviews and dependent merges. Tag `day-2-playable-room`.

---
### Day 3 — Stakeholder intelligence and RAG (6 December)

**Starting state:** seeded case, independent sessions and room UI. **Goal:** ask a stakeholder a question and receive a short, attributed, grounded response in the shared timeline.

**Concepts:** model adapter vs model, structured output, persona, RAG, evidence permission vs relevance, BM25, graph node, bounded context, atomic chat commit.

#### Developer A — AI and retrieval

Branch: `a/day-3-stakeholder-intelligence`.

- [ ] **A3.1 — Model adapter**
  - Configure one server-side provider, typed output validation, timeouts/token caps and fake-model injection. Fake model records inputs and calls for tests. Disable hidden retries or route through accounting. Introduce budget interface now, default to fake mode until paid safeguards are ready. Label fake mode through a safe public status field agreed with B.
  - Files: `backend/app/models/provider.py` (model calls), `fake.py` (predictable test responses), `schemas.py` (typed output), `backend/app/config.py` (server settings), `.env.example` (safe new variables), `backend/tests/test_model_adapter.py` (adapter checks).
  - Depends on A1.3. Verify valid and malformed structured output, timeout, no-key fake mode, and no prompt/secret logging.
- [ ] **A3.2 — Evidence retrieval**
  - Load pinned case; filter by current round, unlock state and stakeholder allowlist before ranking. Use LangChain Documents and BM25Retriever, normalized titles/text/keywords, stable fact-ID order, overlap filtering, maximum four facts under context cap. Return fact IDs and provenance. Never retrieve raw PDF or teacher notes during play.
  - Files: `backend/app/retrieval/evidence.py` (eligibility filter), `bm25.py` (ranking). B owns independent tests.
  - Depends on B2.1/B2.3. Verify a known query retrieves expected facts, paraphrase alias works, no-match returns none; locked exact match never enters ranking.
- [ ] **A3.3 — Stakeholder chat graph**
  - Implement `load_context → select_speaker → retrieve_evidence → generate_reply → validate_reply → return_candidate`. Select explicit recipient or default for Boardroom in server code. Include recent student turns and responder's own replies only. Validate `grounded | insufficient_evidence`, reply text and supplied fact IDs. No match yields deterministic reply without paid call. Commit student and attributed reply together; provider/validation error leaves history unchanged. Integrate request UUID/revision contract, without pretending final concurrency protection is done.
  - Files: `backend/app/workflows/chat.py` (graph), `prompts.py` (persona and context instructions), `backend/app/api/messages.py` (POST route), `backend/app/main.py` (router registration), agreed event-storage helper (A-owned on Day 3).
  - Depends on A3.1/A3.2 and B2.2. Verify exactly one reply per successful send, correct authorship, source citations resolved server-side and no partial message on failure.

#### Developer B — chat UI and independent backend tests

Branch: `b/day-3-boardroom-chat`.

- [ ] **B3.1 — Stakeholder interface**
  - Make four cards selectable; recipient defaults to Boardroom; display explicit names for student and AI messages in one timeline. Add accessible composer and recipient control; selecting a stakeholder changes next recipient, not the chat room.
  - Files: `frontend/src/components/StakeholderCards.tsx`, `BoardroomChat.tsx`, `ChatComposer.tsx` (input and recipient), `frontend/src/pages/DecisionRoom.tsx` (layout integration).
  - Depends on A2.3. Verify changing recipient retains prior messages and selection is visible.
- [ ] **B3.2 — Chat and evidence integration**
  - Call message endpoint with text, optional stakeholder ID, request UUID and expected revision. Update server-confirmed view, show source labels/page references in evidence viewer; disable duplicate send while pending; preserve unsent text on error; use same request ID for network retries and new ID for explicit retry after recorded failure; refresh stale view, ignore old duplicate view. Show fake mode when applicable.
  - Files: `frontend/src/api/messages.ts`, `frontend/src/api/client.ts`, `frontend/src/types/session.ts`, `frontend/src/components/EvidenceViewer.tsx`, `ChatComposer.tsx`, `BoardroomChat.tsx`, `frontend/src/pages/DecisionRoom.tsx`.
  - Depends on B3.1 and A3.3 agreed contract; integrate after backend merge. Verify loading, success, citation click, timeout/error recovery and refresh.
- [ ] **B3.3 — Independent retrieval and chat tests**
  - Write tests using fixture and fake-model inputs: locked fact with exact match, different case, disallowed speaker fact, private notes, no-match, stable tie order, aliases, invalid citation, wrong/missing recipient, default attribution, one model call maximum, no partial commit. Inspect actual prompt inputs and groundedness of fixture answers, not just citation membership. Do not change A's implementation files; file issues for failures.
  - Files: `backend/tests/test_retrieval.py`, `backend/tests/test_chat.py` (independent tests).
  - Depends on A3.1–A3.3 interfaces; write tests early, run after merge. Verify leakage never reaches fake-model inputs and no-match does not call provider.

**Merge order:** A3.1 adapter → A3.2 retrieval → A3.3 chat; B3.1 UI and B3.3 test authoring in parallel; merge B3.2/B3.3 after backend is available. Tests can be reviewed alongside implementation if needed, but `main` must pass.

**Joint gate:** Finance and Operations answer the same question with distinct perspectives and permitted evidence; no-match and bad output behave safely. Both trace UI → API → graph → filtered facts → model → validation → transaction → UI. Explain RAG vs persona prompting vs LangGraph. Learn reviewing code and testing another developer's module. Tag `day-3-intelligent-boardroom`.

---

### Day 4 — Complete simulation loop (7 December)

**Starting state:** functional boardroom chat. **Goal:** complete both rounds and download a transcript. This is the core educational milestone.

**Concepts:** deterministic function, typed rule effects, candidate vs committed result, database transaction, state transition, interpretation vs confirmation, transcript generation.

#### Developer A — student decision experience and backend transcript

Branch: `a/day-4-decision-experience`.

- [ ] **A4.1 — Decision interface**
  - Create decision dialog for approved options and rationale; support free-text strategy interpretation, display mapped option for explicit confirmation, allow edits for ambiguous/unsupported proposals. Prevent duplicate submission. Do not let interpretation itself advance the round.
  - Files: `frontend/src/components/DecisionDialog.tsx`, `frontend/src/api/decisions.ts`, `frontend/src/pages/DecisionRoom.tsx`.
  - Depends on B4.2/B4.3 API contract; use mock responses while B develops. Verify direct and mapped decision flows, ambiguous/unsupported handling.
- [ ] **A4.2 — Results and round transitions**
  - Render persisted structured effects and explanation, preserve earlier results, show updated round brief/evidence, completion state, stale-response recovery and loading. Do not derive actual effects from model text in the UI.
  - Files: `frontend/src/components/ActionResults.tsx`, `CompletionPanel.tsx`, `CaseBrief.tsx`, `frontend/src/types/session.ts`, `frontend/src/pages/DecisionRoom.tsx`, `frontend/src/api/decisions.ts`.
  - Depends on A4.1 and B4.2. Verify round-one second shift shows capacity +12% and waitlist −4 weeks, round two opens, final choice completes; previous results remain.
- [ ] **A4.3 — Transcript builder and download**
  - Implement deterministic Markdown transcript with round, stakeholders consulted, representative questions, decisions, rationales and outcomes in source order. Escape user text, exclude private data, no grades. Build against active-lineage reader interface (initially single branch; A5.1 updates reader for branching). Add authenticated completed-session download route and UI. Coordinate router registration with B (B is sole editor of `main.py` this day; submit route registration request).
  - Files: `backend/app/simulation/transcript.py`, `backend/app/api/transcripts.py`, `backend/tests/test_transcript.py`, `frontend/src/api/transcripts.ts`, `frontend/src/components/CompletionPanel.tsx`.
  - Depends on B4.2 decision event contract and A4.2. Verify download is valid Markdown, includes both rounds, excludes private notes and denies other-session access; incomplete session handled clearly.

#### Developer B — simulation rules and workflows

Branch: `b/day-4-simulation-engine`.

- [ ] **B4.1 — Deterministic rule engine**
  - Implement pure functions for `set`, `increment`, `unlock_fact` only; validate operands/targets; apply to copy of state; return typed structured effects and candidate state. No model or DB side effect inside rule function.
  - Files: `backend/app/simulation/rules.py`, `backend/tests/test_rules.py`.
  - Depends on B2.1 schemas and A2.1 rules. Verify identical input produces identical effects; invalid effects rejected; original state unchanged; second shift example 100→112, 12→8.
- [ ] **B4.2 — Decision workflow and round advancement**
  - Implement `validate_round → resolve_option → apply_rule_to_copy → explain_candidate → return_candidate`. Narration optional, from actual effects and rationale; authored fallback for timeout, invalid output, exhausted budget. Atomically commit state deltas, decision event, evidence release, next round opening and checkpoint, or mark complete on final round. Preserve replay inputs and return updated revision. Use shared auth/command interfaces.
  - Files: `backend/app/workflows/decision.py`, `backend/app/simulation/rounds.py`, `backend/app/simulation/checkpoints.py`, `backend/app/api/decisions.py`, `backend/app/main.py`, `backend/tests/test_decisions.py`.
  - Depends on B4.1, B2.3, A3.1. Verify rollback on commit failure, correct checkpoints, repeatable structured effects, fallback and both rounds with fake model.
- [ ] **B4.3 — Free-text strategy interpretation**
  - Return `mapped`, `ambiguous` or `unsupported`; only mapped may contain a published option ID. Save proposal linked to session, active branch and revision. Confirmation requires same option ID and valid proposal; keep original strategy text with event. Interpretation does not advance revision; stale/foreign proposals rejected.
  - Files: `backend/app/workflows/interpret.py`, `backend/app/api/decisions.py`, `backend/tests/test_decisions.py`, B-owned command storage interface if needed.
  - Depends on B4.2/A3.1. Verify valid mapping, rejected fabricated option ID, no transition before confirmation, stale proposal invalid after other decision/rewind.

**Merge order:** B4.1 → B4.2 event and checkpoint contract → B4.3; A4.1 UI and A4.3 transcript can develop against agreed contracts → merge A4.2/A4.3 after B's actual routes. B registers both sets of backend routes. 

**Joint gate:** finish both rounds using fake model, confirm free-text mapping, see deterministic consequences and download transcript. Test paid path only if budget prerequisites from B6.3 are safely completed; otherwise defer to Day 6/7. Both explain why AI narrates rather than inventing numerical effects and what is committed in a transaction. Tag `day-4-complete-simulation`.

---

### Day 5 — Rewind and Case Studio intake (8 December)

**Starting state:** complete curated simulation. **Goal:** replay from either round opening; upload a supported case and generate editable draft.

**Concepts:** branch lineage, event cursor, snapshot, PDF extraction, structured draft vs published version, teacher-only data, graph execution checkpoint vs simulation checkpoint.

#### Developer A — rewind across the stack

Branch: `a/day-5-rewind`.

- [ ] **A5.1 — Checkpoint and branch storage**
  - Extend round-opening snapshot/lineage helpers. A checkpoint points to inclusive last visible event; traverse parent lineage through cursor then append child events. Validate target belongs to active lineage and pinned case. Create branch from snapshot in transaction; retain original history and session-wide usage. Update student-view projection and transcript to use same active lineage.
  - Files: `backend/app/simulation/checkpoints.py`, `branches.py`, `views.py`, `transcript.py`, branch-specific storage helper in `backend/app/storage/` (agree path; avoid B's draft module), `backend/tests/test_rewind.py`.
  - Depends on B2.3 and B4.2. Verify round-one rewind hides old decision/all later activity; round-two rewind keeps round-one decision; abandoned branch not exported; usage counters unchanged.
- [ ] **A5.2 — Rewind API**
  - Implement authenticated `POST /api/sessions/{id}/rewind` with target checkpoint, request ID and expected revision. Atomically switch active branch; no model calls and no graph. Reject foreign/inactive checkpoints. Use shared lineage view, return new revision. Coordinate router registration with B (sole editor of `main.py` on Day 5).
  - Files: `backend/app/api/rewind.py`, `backend/app/simulation/branches.py`, `backend/tests/test_rewind.py`.
  - Depends on A5.1. Verify no model call, valid rewind and rejected invalid target; repeat after completing new branch.
- [ ] **A5.3 — Rewind interface**
  - Add checkpoint picker/confirmation; call rewind, refresh brief/evidence/chat/results/round/completion together; invalidate stale free-text proposal; handle errors and pending states.
  - Files: `frontend/src/components/RewindDialog.tsx`, `frontend/src/api/rewind.ts`, `frontend/src/pages/DecisionRoom.tsx`, `frontend/src/types/session.ts` (if needed).
  - Depends on A5.2. Verify both opening choices from UI and alternative completion transcript excludes abandoned continuation.

#### Developer B — PDF, drafts and professor intake UI

Branch: `b/day-5-case-studio-intake`.

- [ ] **B5.1 — PDF extraction**
  - Extract text via PyMuPDF off request event loop, preserve one-based page numbers. Accept text-based PDFs only, up to 10 MB, 20 pages and 30,000 extracted characters; reject scanned, encrypted, malformed, oversized PDFs clearly. Persist extracted pages, not binary after parsing. Use cleared or original sample PDF.
  - Files: `backend/app/cases/pdf_parser.py`, `backend/tests/test_pdf_parser.py`, cleared sample in `backend/fixtures/` if rights allow.
  - Depends on A1.3. Verify valid extraction/page references and each unsupported-file path.
- [ ] **B5.2 — Draft generation**
  - Implement draft create/read/generate routes and draft storage with professor notes/objectives/dilemma separate. Studio graph `validate_and_extract → generate_draft → save_draft` and review-ready handoff; generation uses typed facts with page references, roles, options/rules. Treat all supplied text as data, not instructions. Curated copy bypasses PDF/paid drafting. Durable review interrupt and publication complete next day; design interface now. Do not auto-publish.
  - Files: `backend/app/cases/drafts.py`, `backend/app/storage/drafts.py` (draft persistence), `backend/app/workflows/studio.py`, `backend/app/api/drafts.py`, `backend/app/main.py` (register Studio and A's rewind route), `backend/tests/test_drafts.py`.
  - Depends on B5.1/B2.1/A3.1. Verify fake-generated draft persists, curator copy costs zero calls, no student exposure before publication. Real PDF generation with paid provider waits for budget guard.
- [ ] **B5.3 — Case Studio intake UI**
  - Separate Studio screen, PDF or curated copy selection, professor notes/objective/dilemma fields alongside, disclose extracted text/inputs go to configured provider before generation. Show upload/generation errors, progress and review-ready draft summary. Hand off review component contract to A for Day 6.
  - Files: `frontend/src/pages/CaseStudio.tsx`, `frontend/src/components/CaseUpload.tsx`, `frontend/src/api/studio.ts`, `frontend/src/types/studio.ts`, `frontend/src/App.tsx` (navigation).
  - Depends on B5.2 contract; verify both intake modes, disclosure and recoverable invalid file error.

**Merge order:** A5.1/A5.2 and B5.1/B5.2 parallel, using separate storage modules; B registers rewind when A's route is available (separate integration commit); A5.3 and B5.3 independently integrate. Agree single editor for any shared schema/client change.

**Joint gate:** rewind to each opening, complete alternative path and download accurate transcript; separately upload supported PDF and reach persisted review-ready draft; curated-copy path works without model call. Explain branch lineage versus LangGraph execution checkpoint and PDF → typed draft. Tag `day-5-rewind-and-authoring`.

---

### Day 6 — Professor review, publication and safeguards (9 December)

**Starting state:** rewind and Studio intake work. **Goal:** complete teacher workflow and all safety/consistency requirements. Freeze feature set after integration.

**Concepts:** durable graph interrupt/resume, revision, immutable version, idempotency, per-session lock, compare-and-swap, budget reservation, concurrency, retry semantics.

#### Developer A — professor review and cross-stack validation

Branch: `a/day-6-professor-review`.

- [ ] **A6.1 — Professor review interface**
  - Build editable facts/source fields, stakeholder personas/evidence permissions, ordered rounds/options and typed rule effects. Preview student-facing brief. Show field-level validation; editing is not publication. Require meaningful learning objective and dilemma before publish.
  - Files: `frontend/src/components/CaseReview.tsx`, `FactEditor.tsx`, `StakeholderEditor.tsx`, `RoundEditor.tsx`, `CasePreview.tsx`, `frontend/src/pages/CaseStudio.tsx`.
  - Depends on B5.3/B5.2. Verify editing every supported field and student preview excludes teacher-only material.
- [ ] **A6.2 — Draft editing and validation**
  - Implement validation of references, sources, default stakeholder, round order/options, typed effect targets, required professor inputs. PATCH draft using expected revision, return updated revision or field-level errors. Keep validation pure and reusable by B's publishing path; coordinate validation function signature first. Do not modify B's Studio graph, publishing route or draft persistence module without handoff.
  - Files: `backend/app/cases/validation.py`, `backend/app/api/draft_editing.py`, `backend/tests/test_draft_editing.py`, `frontend/src/api/studio.ts`, `frontend/src/components/CaseReview.tsx`. B registers backend route.
  - Depends on B5.2 and A6.1 contract. Verify stale edit rejected, invalid references/effects flagged, required fields enforced and approved revision identified.
- [ ] **A6.3 — Publish, preview and settings integration**
  - Connect approve/publish button to B6.1 endpoint, show success/retry errors, refresh Case Library and start new published case. Add top-bar User settings (text-size browser preference) and bottom-bar Session settings (display name), preserve navigation/focus, consistent pending states and request/revision handling on student and professor mutations. Ensure any new command payload changes agreed with B6.2.
  - Files: `frontend/src/api/studio.ts`, `frontend/src/pages/CaseStudio.tsx`, `CaseLibrary.tsx`, `DecisionRoom.tsx`, `frontend/src/components/UserSettings.tsx`, `SessionSettings.tsx`, `CaseReview.tsx`, frontend API client and DTOs (A is daily frontend shared editor).
  - Depends on A6.2 and B6.1/B6.2 contracts. Verify publish then play; older sessions stay pinned; settings apply after refresh; retries don't create duplicates.

#### Developer B — persistence, command consistency and budget

Branch: `b/day-6-reliability` (split into smaller PRs for review).

- [ ] **B6.1 — Persistent approval workflow and publication**
  - Use AsyncSqliteSaver in separate DB with stable server-generated thread ID; save draft before dedicated `interrupt()` node (no paid call or write before pause); resume same thread via `Command(resume=...)` with approved revision; validate DB draft. Publish immutable version idempotently by `(draftId, approvedRevision)`, preserve old versions. If app commits before graph checkpoint, reuse existing version, never regenerate. Add restart/retry tests.
  - Files: `backend/app/workflows/studio.py`, `checkpointer.py`, `backend/app/cases/publishing.py`, `backend/app/api/publishing.py`, `backend/tests/test_publishing.py`, `backend/app/main.py` (also A6.2 route registration).
  - Depends on B5.2 and A6.2 validation interface. Verify restart while paused, edit/resume same thread, duplicate approval yields one version, no extra paid generation; existing sessions pinned.
- [ ] **B6.2 — Command consistency and isolation**
  - Implement per-session mutation serialization, UUID request hashes, stored result/error, revision compare-and-swap, duplicate matching request lookup before revision validation, changed payload rejection and in-flight recoverable conflict without extra paid call. Reconcile pending commands after restart; explicit retry of interrupted operations uses new request ID. Keep reads available, short transactions, no DB transaction held during model call. Retrofit all relevant student/graph routes through the common interface. Validate auth on every student route, including transcript. Stable codes 409 stale/conflict, 422 invalid, 429 rate/budget, 503 provider/queue.
  - Files: `backend/app/storage/commands.py`, command-specific storage and mutation helper, `backend/app/api/messages.py`, `decisions.py`, `rewind.py`, `drafts.py`, `publishing.py` as needed, `backend/tests/test_consistency.py`. B owns backend route retrofit after A6.2 merges; coordinate any schema migration with both.
  - Depends on earlier request/revision interfaces and all mutation routes. Verify duplicate, changed-payload, stale, in-flight and restart behavior; no extra state transition or call; student reads still work.
- [ ] **B6.3 — Model budget, concurrency and provider recovery**
  - Enforce server-configured token limits, timeout, input/output rates, writable data dir, hard demo-wide ceiling; paid mode requires ceiling. Reserve maximum expected cost before call in transaction, reconcile actual usage, conservatively retain uncertain reservations. Count 12 paid stakeholder attempts per session across branches, count Studio/interpretation/narration against global ceiling; max three paid calls total, bounded waiting. No hidden unmetered retries. Reconcile restart, handle missing key, rate limit, timeout, bad output and exhausted budget; preserve deterministic curated options/outcomes/rewind/transcript. Logs only IDs/status/timing/usage. Run bounded paid smoke if authorized and available.
  - Files: `backend/app/models/usage.py`, `provider.py`, `backend/app/config.py`, `.env.example`, budget-specific storage helper, `backend/tests/test_usage.py`, relevant workflow integration owned by B after coordination.
  - Depends on A3.1 adapter, B2.1 usage schema and B6.2 consistency; early minimal guard may be brought forward if paid test needed. Verify budget/attempt limits including rewind, concurrent reservations, fallback, uncertain calls and fake mode without key; confirm actual paid run separately if possible.

**Merge order:** agree A6.2 validation and B6.1 publishing interfaces early → A6.1/A6.2 review/validation → B6.1 publish → B6.2 common route retrofit → B6.3 budget (or merge earlier independent budget guard) → A6.3 final UI integration. B owns all backend shared routing/command changes; A owns all frontend. Test each PR; don't merge overlapping agent edits.

**Joint gate:** upload PDF, generate draft, restart backend at approval pause, edit, approve, publish exactly once, play new version; verify stale/duplicate commands, session isolation and budget fallback. Explain duplicate click behavior, durable interrupt, immutable version and cost reservation. Tag `day-6-feature-complete` only if gates pass.

---
### Day 7 — Verification and competition readiness (10 December)

**Starting state:** intended feature set frozen. **Goal:** verify reliability, learning value, clean installation and a reproducible demonstration. No major new features.

**Concepts:** integration vs unit tests, regression, clean environment, failure injection, release tag, limitations, educational usability validation.

#### Developer A — system verification and documentation

Branch: `a/day-7-system-verification`.

- [ ] **A7.1 — Backend and reliability tests**
  - Run all tests and exercise three simultaneous browser profiles on one trusted machine. Verify prompts/transcripts isolated; stale and duplicate requests; concurrent paid budget reservations with fake provider; process restart and interrupted commands; private/locked evidence leakage; unsupported/invalid model output; missing key, timeout, rate limits and exhausted budget; rewind and transcript. Run a small paid provider test only if configured and authorized. Report actual results, open bugs, and fix high-priority backend regressions in narrowly scoped PRs.
  - Files: `backend/tests/test_integration.py`, `test_isolation.py`, existing test suite, `docs/daily/day-7-A.md` (backend results); backend bug-fix files only by explicit Issue assignment.
  - Depends on all merged core features and B6.1–B6.3. Verify acceptance checklist below; mark unavailable tests not run, not passing.
- [ ] **A7.2 — Setup and architecture documentation**
  - Document Windows-compatible install, seed, start and test commands, lockfiles, model mode, environment configuration, writable data paths, local URL and how to open three isolated browser profiles. Describe actual modules/data flows and API contracts, current scope and known limitations. Verify production UI/API served from one loopback origin as required by spec; if not already implemented, coordinate a narrowly scoped setup fix with B. Keep keys and private material out of docs.
  - Files: `README.md`, `docs/ARCHITECTURE.md`, `docs/API_CONTRACT.md`, `docs/KNOWN_LIMITATIONS.md`, `.env.example` only if corrected with review.
  - Depends on actual merged implementation, not design alone. Verify commands match code and documented configuration, and both developers can trace system from docs.
- [ ] **A7.3 — Clean installation verification**
  - Clone into fresh directory, follow README with no existing database or developer-specific paths, install locked dependencies, seed, build, run and test in fake mode; verify one-origin local serving. Ask B to independently reproduce on second device. Test data directories are ignored. Fix reproducibility issues in small PRs.
  - Files: `docs/daily/day-7-A.md`, setup files/README only as needed, separate bug-fix branches for defects.
  - Depends on A7.2 and merged release candidate. Verify successful clean setup on both devices, actual versions and commands recorded.

#### Developer B — product verification and demo

Branch: `b/day-7-product-verification`.

- [ ] **B7.1 — UI and usability tests**
  - Exercise all user and professor flows, compare with layout reference if available, check desktop three-pane layout, keyboard focus, readable text, loading/error/empty states, recipient switching, preserved unsent text, reload, settings, stale responses, rewind, transcript, invalid PDF and edit/publish errors. Confirm no private fields in student-facing data. Run frontend build and tests. Fix critical UI issues only; coordinate any shared API change with A.
  - Files: `frontend/src/` (assigned bug fixes only), relevant frontend tests, `docs/TEST_REPORT.md` (B owns combined report; A supplies results via own daily log).
  - Depends on integrated Day 6. Verify actual manual and automated outcomes and record remaining defects.
- [ ] **B7.2 — Learner playtest**
  - Invite available learners (ideally a small group of five) and a management faculty reviewer if available. Give them the case without coaching the decision. Observe whether they can identify the dilemma, use evidence, articulate stakeholder trade-offs, make and justify a choice, interpret consequences and rewind. Check professor authoring usefulness. Record anonymous feedback, no confidential content or invented data. Prioritize comprehension and reasoning, not number of chat turns; no claim of proven learning efficacy from a tiny sample.
  - Files: `docs/PLAYTEST.md` (protocol, actual participant count, observations, fixes, limitations).
  - Depends on stable demo and availability. Verify real feedback recorded; if participants unavailable, log internal walkthrough separately and note external validation pending.
- [ ] **B7.3 — Demo preparation**
  - Prepare concise competition narrative: passive case reading vs active managerial decision; show two distinct stakeholder perspectives, a consequential sourced fact, justified choice, deterministic result, second round, rewind and transcript; then demonstrate professor review/publish. Prepare screenshots only of real functionality, fallback fake-model demo explicitly labeled, cleared material, and known limitations. Do not claim grading, real classroom multi-device deployment or untested features. Rehearse together and time actual run.
  - Files: `docs/DEMO_SCRIPT.md`, `docs/TEST_REPORT.md`, cleared screenshots under agreed `docs/demo/` if useful.
  - Depends on B7.1, A7.1 and A7.3. Verify both can run full demo and explain the other person's modules; offline/keyless demo works.

**Merge order:** prioritize blocking fixes; backend bugs owned by A, frontend by B, shared changes coordinated before edits. Merge fixes into `main`, rerun full suite, verify clean install, update docs/test report, then tag exact tested commit. If gates fail, use release-candidate/partial milestone and report the gaps rather than claiming feature-complete.

**Joint gate:** both developers independently start and explain the application, demonstrate end-to-end curated and professor flows, verify three profiles, repeat from clean clone, and sign off on actual test evidence. Learn release tags and reverting regressions. Tag `v1.0.0-competition` only if the agreed gates pass.

## 5. Final acceptance checklist

Derived from `docs/TECHNICAL_DESIGN.md` §11 and the agreed development plan. Record evidence (test names, actual results, commit hash, or manual walkthrough) in `docs/TEST_REPORT.md`. An unchecked item is not a pass.

- [ ] Curated case starts without paid setup call; four stakeholders and the three-pane layout are visible.
- [ ] Top and bottom settings work; keyboard focus, empty/loading/error states and session reload are usable.
- [ ] Direct addressing selects correct persona; default Boardroom responder; at most one paid stakeholder reply per send.
- [ ] Evidence is grounded and cited; locked/other-case/disallowed/private evidence never reaches model input; no-match and invalid citation handled.
- [ ] Deterministic rules reproduce identical effects; free text requires explicit mapped-option confirmation.
- [ ] Both rounds work; prior results remain; authored fallback used if narration unavailable or over budget.
- [ ] Rewind either opening restores the appropriate evidence/chat/results and uses zero model calls; usage counters survive rewind.
- [ ] Completed transcript excludes abandoned continuation, private data and grades; cross-session transcript access denied.
- [ ] Professor can upload supported PDF or create curated copy; add notes/objectives/dilemma, generate, edit, preview and publish; disclosure before provider call.
- [ ] Invalid/scanned/encrypted/oversized files rejected clearly; draft review survives process restart; retrying approval creates one immutable version; older sessions remain pinned.
- [ ] Three concurrent local browser profiles remain isolated, including prompts and transcript reads.
- [ ] Duplicate/stale/in-flight requests cause no extra transition or paid call; committed state survives refresh/restart.
- [ ] Provider timeout/rate limit/bad output/missing key/budget exhaustion are recoverable; no-key curated decisions, rewind and transcript still work.
- [ ] Fake model is clearly labeled when used in demo; any actual paid-provider verification is recorded separately.
- [ ] Clean installation on both developers' devices succeeds; production UI and API served from one trusted loopback origin.
- [ ] Both developers can explain the overall architecture and each other's work; test report and limitations are truthful.

## 6. Daily working routine

Suggested allocation per person (5 hours):

| Time | Activity |
| --- | --- |
| 20 min | Joint planning, dependencies, file owners, API contract |
| 30 min | Understand today's feature, files, function responsibilities |
| 120 min | Bounded coding-agent implementation tasks |
| 60 min | Review diffs, manual tests, automated tests, small fixes |
| 40 min | PR reviews, merges and integration on both devices |
| 30 min | Teach-back, learning logs and next-day handoff |

If work overruns, report it rather than skipping peer review or safety tests. Agree together which pending task should move. Each developer must explain their implementation to the other, and each should be able to trace at least one request through the other developer's work. Avoid spending hours on unrelated tutorials.

For each changed file, be able to answer: Why does it exist? What inputs does it receive? What outputs or state changes does it produce? What calls it? What does it call? What failure cases are handled? How do we verify its behavior? Which key functions do we need to understand to change it safely?

## 7. Bounded coding-agent task prompt

Use this template for each numbered subtask, substituting the real task ID, owners and allowed files. Paste into a fresh task session on the correct branch. The agent must inspect the repository before proposing changes.

```text
Read AGENTS.md, docs/TECHNICAL_DESIGN.md, docs/DEVELOPMENT_PLAN.md and
relevant docs/API_CONTRACT.md / docs/DECISIONS.md. Inspect the existing files.

I am Developer [A/B], on Day [N], implementing task [ID and title].
Current branch: [branch]. Prerequisites: [merged tasks / agreed interface].
Objective: [copy the relevant task objective from DEVELOPMENT_PLAN.md].
Allowed files: [exact paths]. Other developer owns: [files/areas].
Acceptance criteria: [copy task verification].

Before coding, explain in beginner-friendly language:
- Why each new or changed file is needed.
- Its inputs, outputs and dependencies.
- The important proposed functions and execution/data flow.
- How I will verify the feature and what assumptions you are making.
Wait for my approval of the proposed implementation plan.

After approval, implement only this task. Do not change shared contracts,
dependencies, schemas or another developer's files without approval.
If an additional file is needed, stop and explain why before editing it.
Run relevant tests. Do not conceal failures or invent test results.

After coding, summarize changes, important functions, data flow, tests and
actual results, manual verification steps, limitations and follow-up needs.
Do not commit, push, merge or start another task. I will do Git operations.
```

### Worked example: A3.2 — Evidence retrieval

```text
Read AGENTS.md, docs/TECHNICAL_DESIGN.md, docs/API_CONTRACT.md and the
Day 3 section of docs/DEVELOPMENT_PLAN.md.
I am Developer A. Implement only task A3.2, scoped evidence retrieval.
Case schemas, published versions and sessions already exist.

Allowed files:
- backend/app/retrieval/evidence.py
- backend/app/retrieval/bm25.py
Do not modify frontend, DB schema, API contracts or independent tests.
Developer B owns backend/tests/test_retrieval.py and test_chat.py.

Before coding, explain file responsibilities, inputs/outputs, dependencies,
proposed functions, and why permissions must be applied before ranking.
Wait for my approval.

Requirements: load pinned case; filter by active round, unlock conditions
and speaker allowlist; exclude other cases, private notes and raw PDF;
rank eligible facts with BM25 and normalized terms; stable fact-ID order;
return up to four records with source refs under context cap; no match
returns none. Do not add embeddings or vector storage.

After coding, explain the data flow and manual verification; run available
checks without editing B's tests. Report assumptions, failures or required
changes outside your allowed files. Do not commit or push.
```

## 8. Permanent coding-agent instructions — copy into root `AGENTS.md`

The following is the proposed actual content. Keep it as a separate file in the repository for automatic agent discovery; this document alone does not activate those instructions.

```markdown
# Decision Room AI — Coding Agent Instructions

## Project context
This is a seven-day competition prototype built by two college students
with limited development experience. Coding agents implement bounded tasks;
humans own requirements, review, tests, decisions and Git operations.
Read docs/TECHNICAL_DESIGN.md (implementation source of truth),
docs/DEVELOPMENT_PLAN.md (tasks and ownership), and relevant API contracts.
Inspect the current implementation; do not rely on chat history alone.

## Working rules
- Implement only the explicitly assigned task and allowed files.
- Inspect existing files before creating new ones; avoid premature scaffolding.
- Do not introduce frameworks or dependencies without approval.
- Do not modify shared API contracts, DB schemas, dependencies or another
  developer's work without explicit coordination.
- If more files or interface changes are needed, explain and request approval.
- Never expose credentials, session secrets, private PDFs, teacher notes,
  student text or local DBs. Never log prompts or secrets.
- Default to fake model for tests; paid calls require configured hard budget.

## Learning requirements
Before coding, explain the proposed files, their responsibilities,
inputs/outputs, dependencies, important functions and testing plan.
Wait for human approval. After coding, explain key functions, data flow,
changes and verification in beginner-friendly project-specific language.
Avoid unnecessary framework tutorials.

## Quality requirements
Use readable code, clear names, types and understandable error handling.
Implement and run relevant tests in assigned file boundaries. Preserve
working behavior; do not suppress errors or weaken requirements to pass tests.
Report actual outcomes and explicitly distinguish tests not run.

## Git restrictions
Do not commit, push, merge, force-push, rebase or delete branches without
explicit permission. Humans review changes and perform Git operations.

## Completion report
- Task ID and status
- Files created/modified and their responsibilities
- Feature behavior and key data flow
- Important decisions and assumptions
- Tests performed and actual results, including failures
- Manual verification instructions
- Known limitations and dependencies for subsequent tasks
Stop after the assigned task.
```

## 9. Git workflow and practical commands

Use the following commands in a terminal (examples use Developer A's task; substitute real paths/branch). Check current status before switching branches. Do not discard work. On initial setup, B clones the GitHub repository using its actual URL.

```bash
# Once per developer (use your own identity)
git config --global user.name "YOUR NAME"
git config --global user.email "YOUR EMAIL"
git clone YOUR_REPOSITORY_URL
cd decision-room-ai

# Start a task when the working tree is clean
git status
git switch main
git pull --ff-only origin main
git switch -c a/day-3-retrieval

# Agent implements only assigned task; inspect changes yourself
git status
git diff
# Run tests and manual verification before staging

git add backend/app/retrieval/evidence.py backend/app/retrieval/bm25.py
git diff --staged
git commit -m "feat(retrieval): add scoped evidence retrieval (A3.2)"
git push -u origin a/day-3-retrieval
```

For new untracked files, `git diff` alone will not show content; open and review them, then inspect the staged diff. Create PR on GitHub targeting `main`, link the Issue (`Closes #<actual issue number>` where applicable), and have the other developer review. If new commits arrived on `main`, integrate them on your branch (agree merge strategy; do not force-push). Resolve conflicts deliberately and rerun tests. Merge only when the prerequisite PRs are merged and review passes. Both then pull `main` and verify.

```bash
# After merge and once worktree is clean
git switch main
git pull --ff-only origin main
# Run joint milestone verification here
# Only the designated daily release owner creates the tag, once
git tag -a day-3-intelligent-boardroom -m "Verified Day 3 milestone"
git push origin day-3-intelligent-boardroom
```

If a merged commit causes a regression, create a new fix branch or use `git revert <commit>` on a reviewed branch, test and merge through PR. Do not reset or rewrite shared history. Learn merge conflicts only when they occur; compare both versions, discuss intended combined behavior and test the result.

**Suggested commit prefixes:** `feat`, `fix`, `test`, `docs`, `chore`, `refactor`. Make meaningful feature/test/doc commits during development; avoid arbitrary quotas or fabricated activity.

**Daily Git learning:** Day 1 clone/branch/stage/commit/push/pull/PR; Day 2 Issues, diffs and dependent PRs; Day 3 peer tests, review/revert; Day 4 integration and tags; Day 5 parallel branches/conflicts; Day 6 bug fixes and feature freeze; Day 7 releases and clean clones.

Reference: [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow).

## 10. Issue, PR and daily-log templates

### GitHub Issue (one per subtask)

```markdown
## Task [ID] — [title]
Owner: Developer A/B
Day: N
Prerequisites: [task IDs / API contract]
Allowed files: [paths]
Shared-file editor: [owner, if relevant]
Objective: [observable feature]
Out of scope: [other tasks / prohibited edits]
Acceptance criteria:
- [ ] [test or manual verification]
- [ ] Peer reviewed and merged
Evidence: [PR, tests, actual results]
Blockers / assumptions: [none or details]
```

### Pull request

```markdown
## Task and issue
Task ID: ...
Closes #...
## What changed and why
## Files / module responsibilities
## API, schema or dependency changes (if agreed)
## Verification (commands, actual results, manual checks)
## Limitations / assumptions / known failures
## Reviewer checklist
- [ ] Scope and ownership respected
- [ ] I understand the data flow and key files
- [ ] No secrets/private data; tests and actual results reviewed
- [ ] Prerequisites merged; integrated behavior verified
```

### Daily handoff (`docs/daily/day-N-A.md` or `day-N-B.md`)

```markdown
# Day N — Developer A/B
Date:
Completed task IDs / PR links:
Merged commit or milestone:
Files I can explain:
Data flow I learned:
Test commands and actual results:
Decisions / trade-offs (link DECISIONS.md or Issue):
Blocked or unfinished work:
Shared contracts or handoffs for teammate:
What I learned from my teammate's work:
Next task and prerequisites:
```

### Decision log (`docs/DECISIONS.md`)

```markdown
## [date / task ID] — [decision title]
Context:
Options considered:
Chosen approach and why:
Consequences / limits:
Approved by:
PR / evidence:
```

### Progress snapshot (`docs/PROGRESS.md`, optional)

```markdown
Last verified commit:
Current day:
Completed/merged task IDs:
In review:
Blocked:
Next prerequisites:
Verified milestones:
Acceptance gates not yet passed:
```

Keep GitHub Issues and PRs authoritative for live status. Assign a single editor to shared progress/decision files, or add decisions through reviewed PRs.

## 11. Feasibility, risks and cut rules

The technical specification originally allowed ten days. Compressing it into seven is ambitious even with coding agents, particularly for two beginners. This is a target plan, not a validated time estimate. The most complex work is Day 6 (durable review, consistency, usage budgets) and integration across independently developed branches. Start contracts, storage schemas, request IDs, authorization, transaction boundaries, budget hooks and test seams early; do not postpone their design until Day 6. Move individual tasks earlier if both owners agree and prerequisites are ready. Keep the fake model working from Day 3 and protect the end-to-end curated milestone by Day 4.

If behind schedule, prioritize:

1. One reliable, pedagogically coherent curated case: student room, grounded chat, deterministic decisions and both rounds.
2. Rewind and truthful transcript; keep isolation, authorization, validation, transactional consistency and budget safeguards for any shipped functionality.
3. Professor workflow: curated copy, review and publication; complete supported PDF authoring and durable review if possible. A bounded demonstration is not equivalent to full spec compliance; explicitly disclose what is missing and get team approval before cutting requirements.
4. Cosmetic polish, extra content and optional enhancements last. No new frameworks or feature additions on Day 7.

Never trade away privacy, evidence boundaries or paid budget protections to make a demo look complete. If those safeguards fail, disable the affected capability or use the clearly labeled fake model and report the limitation. Do not present unbuilt features as live. Preserve time to test and rehearse.

**Decisions made in this planning document:** proposed dates/hours, rotation and task IDs, folder/file names, branch/tag conventions, test ownership, merge sequence, issue templates, and fake-first paid-test gating. These are planning choices, not new product requirements. The latest technical design remains authoritative; confirm with your teammate and update the plan/decision log as actual implementation evolves. The actual provider choice, credentials/budget, dependency versions, exact repository setup, case reuse permissions, UI reference asset availability, participant/faculty availability and test outcomes remain to be established. This document does not create GitHub Issues, implement the application, or verify it runs.

## 12. Useful implementation references (consult only as needed)

The technical design already lists these references. Use them for the current task, not as a prerequisite course.

- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) — Days 1 and 3.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — Days 1 and 6.
- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) and [SQLite saver](https://reference.langchain.com/python/langgraph.checkpoint.sqlite) — durable review.
- [LangChain models and structured output](https://docs.langchain.com/oss/python/langchain/models) — model adapter.
- [BM25Retriever document interface](https://reference.langchain.com/python/langchain-community/retrievers/bm25/BM25Retriever/from_documents) — scoped retrieval.
- [SQLite isolation and WAL](https://www.sqlite.org/isolation.html) — storage and concurrency.

**Final principle:** Let agents write the implementation, but let the two of you own the architecture, decisions, understanding, testing, Git history and competition claims.
