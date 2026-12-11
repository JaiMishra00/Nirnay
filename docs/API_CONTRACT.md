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

## Day 3 chat handoff

- `GET /api/model-status` returns `{"mode":"fake"}` in the default local demo. The mode is public and the response contains no provider configuration. OpenAI mode requires server-side pricing and a positive budget ceiling.
- `POST /api/sessions/{id}/messages` takes the same Bearer access secret as the session read. Send `{"requestId":"caa48ee0-c7f5-4dc3-8ad2-3a665c682128","expectedRevision":0,"text":"What limits capacity?","stakeholderId":"operations"}`. Text is trimmed and must be 1–2,000 characters. Omit `stakeholderId` or send `null` for Boardroom.
- Send `discuss: true` to permit one additional stakeholder response. Ordinary sends default to one reply. The server chooses the second speaker from other stakeholders with matching, released evidence.
- A successful send returns HTTP 200 with `{messages, view}`. `messages` contains the student question, the first reply, and the second reply if one was generated. They also appear in `view.chat` and subsequent reads. Each entry has `id`, `senderName`, `text`, and `citations`. Stakeholder replies include `stakeholderId`. The second reply adds `replyToId` pointing to the first reply and `responseType` of `support` or `challenge`. If no second reply was saved for a discussion, the first includes `discussionOutcome` of `no_eligible_stakeholder`, `no_supported_response`, or `unavailable`.
- Each citation contains `factId` and `source` (`label` and optional one-based `page`). Use `factId` to link to the released exhibit. The server renders the full text of verified exhibits alongside fixed role-based questions. An insufficient-evidence first reply has no citations.
- A send advances the revision once. Repeating a request ID with the same normalized payload replays its recorded success or failure. Reusing it with a different payload returns 409 `request_id_conflict`. In-flight duplicates return 409 `command_pending`. A stale new request returns 409 `stale_revision`. Refresh on stale revision and ignore any replayed view older than the current view.
- If the first reply fails output validation, save the highest-ranked eligible exhibit as a reply with `evidenceFallback: true`, `senderName: "Case evidence"`, and no `stakeholderId`. The turn ends there. If retrieval found no match, the existing insufficient-evidence response applies.
- Command errors use `{"detail":{"code":"…","message":"…"}}`. An unknown recipient returns 422 `unknown_stakeholder`. Provider timeout and unavailability return 503 with `provider_timeout` or `provider_unavailable`. Provider rate limiting returns 429 `provider_rate_limit`. Keep the student's input on error. Use a new request ID for an explicit retry of a recorded failure.

## Decisions, rewind and transcript

All routes use the session's Bearer access secret.

| Method and path | Request and result |
| --- | --- |
| `POST /api/sessions/{id}/interpret` | `{requestId, expectedRevision, strategy}` returns `{status, optionId?, proposalId?}`. Only a mapped strategy includes a proposal and published option. |
| `POST /api/sessions/{id}/decisions` | `{requestId, expectedRevision, roundId, optionId, rationale, proposalId?}` returns `{outcome, view}`. Confirming a proposal requires the current branch and revision. |
| `POST /api/sessions/{id}/rewind` | `{requestId, expectedRevision, checkpointId}` returns the restored view with a new active branch and revision. A foreign or abandoned checkpoint is rejected. |
| `GET /api/sessions/{id}/transcript` | Completed active lineage as a Markdown attachment. Active sessions receive `409 session_incomplete`. |

Checkpoint summaries also include `roundTitle` on newly returned views. A second mutation during a pending command returns `409 scope_busy`. After a server restart, repeating an interrupted command returns `503 command_interrupted`; refresh before issuing a new request ID.

## Case Studio

| Method and path | Request and result |
| --- | --- |
| `POST /api/drafts` | Multipart form with `requestId`, one of `pdf` or `sourceVersionId`, `teachingNotes`, newline-separated `learningObjectives`, and `dilemma`. Returns a draft at revision 0. A matching intake retry returns the same draft ID. |
| `GET /api/drafts/{id}` | Current draft with professor inputs, extracted page text, candidate when available, and the published version ID after approval. |
| `GET /api/drafts/stakeholder-templates` | The professor-facing catalog of reusable stakeholder templates. |
| `POST /api/drafts/{id}/generate` | `{requestId, expectedRevision}` returns the editable draft after reaching the durable review pause. |
| `PATCH /api/drafts/{id}` | `{requestId, expectedRevision, candidate, teachingNotes, learningObjectives, dilemma}`. Accepts an array for learning objectives and returns the saved revision. Field-level errors appear in `detail.fields` with `field` and `message` members. |
| `POST /api/drafts/{id}/publish` | `{requestId, expectedRevision}` approves the saved revision and returns its published case preview. A repeat approval returns the same version. |

Draft APIs are for the trusted local professor workstation. Student case and session APIs use public projections. The app serves all routes on loopback.

## Local accounts and saved progress

- `POST /api/account/register` accepts `{username, password, role, classCode?}`. A professor receives a generated class code. A student can join that professor's class at registration. `POST /api/account/login` accepts `{username, password, role?}` and checks the role if supplied. Both set an HTTP-only cookie. `GET /api/account` returns the signed-in account or `null`. `POST /api/account/logout` revokes the cookie session.
- `GET /api/account/simulations` lists simulations owned by the signed-in account. Starting a simulation while signed in saves it to that account. Account-owned sessions accept the owner cookie. Guest sessions continue to accept their original session bearer. `POST /api/sessions/{id}/claim` transfers a guest session to the signed-in account using the guest bearer as proof.
- `GET /api/account/class` is professor-only and returns enrolled students, active progress, and activity metadata from all attempts. It excludes session credentials, notes, chat text, rationales, and teaching inputs. Case Studio requires professor access once a professor account exists, and new drafts are private to their creator.
- `GET` and `PUT /api/sessions/{id}/notes` read or save private notes as `{text, revision}`. Edits require the current notes revision. Notes are session-wide and survive a rewind.
- Session views include a public `archetype` where available and chronological `activity` across all attempts. Entries marked `active: false` belong to a previous attempt. Replays of successful commands from an older branch return `409 stale_revision` when they would expose the prior branch response.
- Professors can assign a published version with `POST /api/account/assignments` and `{caseVersionId}`. `GET /api/account/assignments` returns professor totals or the signed-in student's assigned cases and session status. An enrolled student passes `{caseVersionId, assignmentId}` to `POST /api/sessions` to start or resume their dedicated assignment session. The account cookie authorizes that session.
- A published stakeholder can include profile instructions and template selections, which drive evidence selection and are excluded from student profile responses.
- `GET /api/model-status` returns the configured mode, including `ollama` for the local provider, `gemini` for Google Gemini, `anthropic` for Claude, and `cline` for Cline's gateway. The route does not contact a provider or disclose credentials.
