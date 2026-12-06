# API Contract

## Day 1 health check

`GET /api/health` takes no parameters or authorization. When the process can serve requests it returns HTTP 200 with `Content-Type: application/json`.

```json
{"status":"ok"}
```

The check covers API availability. It performs no model or database calls. For local development, forward `/api` unchanged from Vite to `http://127.0.0.1:8000`. The health route is also described by the generated OpenAPI schema at `/openapi.json`.

## Day 2 case fixture and storage contract

`backend/fixtures/price_of_growth.json` is the complete version 1 example. A published case has a stable `id` for a particular version and a `caseId` shared by all its versions. `version` is a positive integer and the current `schemaVersion` is `1`. Each `(caseId, version)` identifies one immutable published record.

- `stakeholders` contains named personas with `evidenceIds` referencing the case's `facts`. `defaultStakeholderId` identifies one of those stakeholders.
- `rounds` is in play order and each entry includes `id`, `title`, `brief`, and ordered `options`. Each option includes `id`, `label`, `description`, and a rule with `id`, `effects`, and `fallbackExplanation`.
- Facts include `availableFromRound` referencing a round ID and optional Boolean `requiresUnlock` (default `false`). When that flag is true, the fact ID must also be present in the active branch's unlock set before release. Sources have a `label` and optional one-based `page`.
- `initialState` maps variable names to JSON scalars (string, Boolean, integer, or finite number). `set` uses a declared variable and a value of the same kind (integers and finite numbers share the numeric kind). `increment` requires a declared numeric variable and a numeric operand. `unlock_fact` takes a case-local `factId`.
- Professor inputs, including teaching notes and learning objectives, are stored separately from candidate case data in drafts. Published cases are internal records. Student responses use explicit public fields, with evidence filtered by release conditions.

```json
[
  {"op":"set","variable":"allocationPolicy","value":"limited"},
  {"op":"increment","variable":"capacityIndex","value":12},
  {"op":"unlock_fact","factId":"allocation-review"}
]
```

From `backend`, run `uv run --locked python -m app.cases.seed decision_room.sqlite` to initialize and seed a local database. Repeating the command with the same fixture succeeds without adding another row.

## Day 2 public API handoff

The following payloads reflect the provisional frontend types. B2.2 implements the routes.

- `GET /api/cases` returns an array of cards such as `{"caseVersionId":"price-of-growth-v1","title":"The price of growth","brief":"You are the acting CEO of Valdoro Motors."}`. `GET /api/cases/{versionId}` returns a card with `publicDilemma` added.
- `POST /api/sessions` accepts `{"caseVersionId":"price-of-growth-v1"}` and returns `sessionId`, `accessSecret`, and `view`. `GET /api/sessions/{id}` takes `Authorization: Bearer <accessSecret>` and returns the view directly. Persist only the hash of the access secret.
- The student view contains `sessionId`, `caseVersionId`, `activeBranchId`, `revision`, `title`, `brief`, `publicDilemma`, `currentRound` (`id`, `title`, `brief`), `stakeholders` (`id`, `displayName`, `role`, optional `portrait`), `releasedEvidence` (`id`, `title`, `text`, `source`), `chat`, `results`, `checkpoints`, and `status` (`active` or `completed`). Initial `chat` and `results` are empty. Checkpoint summaries contain `id` and `roundId`.
