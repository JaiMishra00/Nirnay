# Decision Room AI — implementation specification

For the coding agent and two developers building the ten-day competition prototype.

Use this document as the implementation source of truth. It supersedes the initial technical design PDF. The workspace contains design artifacts. Begin with the first milestone in [Build order](#10-build-order).

## 1. Scope and decisions

Decision Room AI puts one student in a management case simulation. The student consults AI stakeholders, makes decisions, observes their consequences, and can restart from a saved round opening. The server supports three simultaneous independent student sessions.

| Area | Prototype behavior |
| --- | --- |
| Default mode | Start a pre-curated case from the Case Library with its published settings. Ship one polished two-round case, **The price of growth**, about a luxury automaker considering expansion. |
| Professor mode | In Case Studio, customize a curated copy or upload a text-based PDF. Side-panel fields capture teaching notes, learning objectives, and the intended decision dilemma. Review, edit, and publish the case locally. |
| Stakeholders | One shared conversation per student session. Distinct stakeholder personas, explicit sender names, and one response per send. |
| Outcomes | The student chooses a published option or proposes a free-text strategy and supplies a rationale. Deterministic rules produce consequences. The model can map a strategy to an option and explain the computed result. |
| Rounds and rewind | Run multiple ordered rounds. Rewind to a saved round opening by creating a fresh branch. |
| Completion | Export a concise interaction transcript covering stakeholders consulted, representative questions, decisions, rationales, and outcomes. No scoring or grading. |
| Deployment | Localhost on one trusted computer, no accounts or sign-in, three isolated browser profiles, a configurable paid API budget. |

## 2. UI and main flows

[Latest layout mockup based on the user's sketch](output/design/decision-room-three-pane.png)

### Student Decision Room

| Region | Required content and behavior |
| --- | --- |
| Top bar | Product name, Case Library navigation, round indicator, **User settings** at the top right. Store text-size preference in browser storage. |
| Left pane | Case brief, current dilemma, and released evidence. Evidence opens approved fact text and its source or page reference. |
| Center, upper | Horizontal stakeholder cards with portraits, names, and roles. Four roles in the fixture: Finance, Operations, Brand, and Strategy. Selecting a stakeholder directs the next message to them in the same room. |
| Center, lower | One scrollable **Boardroom chat** timeline. Show the sender name on every message. Keep the composer at bottom center with a recipient control that defaults to **Boardroom**. |
| Right pane | **Action results** shows committed decisions and effects in active branch order. Show a short empty state until the first decision. Prior-round results remain visible as the session advances. |
| Bottom bar | **Session settings** for local session preferences such as the student's display name. Put **Rewind** and **Make decision** at the lower right. Offer transcript download on completion. |

Use the reference's ivory background, evergreen controls, serif case title, and clear three-column desktop layout. Include keyboard focus, loading, empty and error states. Preserve an unsent message on error, refresh the active branch from the server after a stale request, and rehydrate the session after a page reload.

### Case Library and Case Studio

- The Case Library exposes one-click play for published cases and a separate Case Studio entry. Starting a curated case needs no paid setup call.
- Case Studio offers PDF upload or curated-copy creation with the professor inputs alongside. Before draft generation, disclose that extracted text and teacher inputs will go to the configured model provider. Use cleared sample material for the demo.
- A review form shows editable fact text and sources, stakeholder profiles, round prompts and options, and their consequence rules. Preview the student-facing brief. Surface validation errors next to the fields and publish an immutable case version after review.

## 3. Stack and module boundaries

| Layer | Choice |
| --- | --- |
| Frontend | React, TypeScript, Vite. Proxy the API in development. Serve the production UI and API from one loopback origin. |
| API and validation | Python, FastAPI, Pydantic. One server worker. Use async handlers for model work and keep PDF extraction off the request event loop. |
| LangGraph | Explicit StateGraph workflows for chat, Case Studio, and decision preparation. Case Studio uses a durable checkpointer for human review. |
| LangChain | Use a standalone model provider integration with structured outputs and a small adapter for timeout, token caps, metering, and test injection. Use Document and BM25Retriever for local retrieval. |
| Storage | SQLite on local disk. The application DB owns domain state. A second SQLite file uses AsyncSqliteSaver for Case Studio graph execution. |
| PDF parser | PyMuPDF, with extracted text mapped to one-based page numbers. |

Scaffold `frontend/` and `backend/`. Keep backend modules for API, case publishing, retrieval, workflows, simulation, and storage. Keep fixture cases and fake-model tests alongside backend code. On day one, resolve compatible dependency versions, lock them, and smoke-test a structured model response, a BM25 query, and an interrupt/resume against SQLite. Keep the model and provider configuration server-side.

## 4. Data contracts

Use stable case-scoped string IDs, validated JSON for small typed payloads, immutable published versions, and SQLite foreign keys and uniqueness constraints. Proposed application tables are `case_drafts`, `case_versions`, `sessions`, `branches`, `round_checkpoints`, `events`, `commands`, and `model_usage`.

| Record | Fields and invariants |
| --- | --- |
| CaseVersion | `id`, `caseId`, `version`, `schemaVersion`, `title`, `brief`, `publicDilemma`, `stakeholders`, `defaultStakeholderId`, `facts`, `initialState`, `rounds`. Teacher notes and private objectives are separate, with no student-facing projection. |
| Stakeholder | `id`, `displayName`, `role`, `persona`, `evidenceIds`, optional portrait. Evidence IDs allowlist what this persona may cite, subject to release rules. |
| Fact | `id`, `title`, `text`, `keywords`, `source`, `availableFromRound`, optional `requiresUnlock`. Source includes a label and optional one-based page. A fact appears to the student once its release conditions pass. |
| Round and option | Round has `id`, `brief`, and ordered `options`. Each option has `id`, `label`, `description`, and one rule. Use fixed round order in the prototype. |
| Rule | `id`, validated `effects`, `fallbackExplanation`. Support `set`, `increment`, and `unlock_fact` with typed operands against declared variables or valid fact IDs. Execute only these operations. |
| Session | `id`, hashed session secret, pinned `caseVersionId`, `activeBranchId`, monotonic `revision`. Pinned case stays unchanged across rounds and rewind. |
| Branch | `id`, `sessionId`, optional `parentCheckpointId`, and current state with `status`, `roundId`, `variables`, `unlockedFactIds`. |
| RoundCheckpoint | `id`, `branchId`, `caseVersionId`, `roundId`, snapshot of current state, and inclusive event cursor. Capture at session creation and each round opening. |
| Event | `id`, `branchId`, sequence, `roundId`, type, typed payload, timestamp. Types include student message, attributed stakeholder reply, committed decision with structured effects, and round opened. |
| Command | Scope ID, request ID, request hash, status, and stored result or error. A paid attempt has a separate usage record and reservation. |

Cases in Studio have editable drafts, including professor inputs separate from the proposed published data. Publishing validates all references, round order, options, sources, default stakeholder, and effect targets. A new approved edit creates a new version for subsequent sessions. Preserve older versions for existing sessions.

Use the automaker fixture to pin one end-to-end example. Start with capacity index 100 and a 12-week waitlist. Choosing **Add a second shift** increments the capacity index by 12, reduces the waitlist by four weeks, and opens the **Market response** round with the approved market update. The right pane shows **Capacity +12%** and **Waitlist −4 weeks**. In the fixture, give round one at least one different option and give round two a fresh decision with its own rules. Keep at least one round-two fact locked at the first opening so the retrieval and rewind checks have a concrete target.

## 5. Graphs and decisions

Use typed JSON-serializable graph state and explicit control flow. Supply model and storage clients outside graph state. Keep rule functions testable without LangGraph. Only the long-lived Studio workflow needs a persistent execution checkpoint.

### Shared boardroom chat

`load_context → select_speaker → retrieve_evidence → generate_reply → validate_reply → return_candidate`

1. Read the active case version, branch, round, and bounded recent chat. For model context, pass recent student turns and the responder's own replies. Other stakeholders' replies stay visible on the shared timeline.
2. Use the addressed stakeholder, or the case's configured default stakeholder for a message to **Boardroom**. Pick the speaker in application code. Server-side identity determines the reply's author.
3. Retrieve eligible evidence as described below. Generate a short in-character structured response with `status: grounded | insufficient_evidence`, `reply`, and `factIds`. Require at least one fact ID for a grounded reply, and validate that every cited ID was supplied. On a no-match retrieval, return a deterministic insufficient-evidence reply without a paid call.
4. Commit the student message and attributed reply together. On provider failure or invalid output, leave the conversation unchanged and let the student retry their preserved input. Return the updated revision on success.

### Case Studio review

`validate_and_extract → generate_draft → save_draft → await_professor_review → publish_version`

- Accept only text-based PDFs, initially up to 10 MB, 20 pages, and 30,000 extracted characters. Reject scanned, malformed, encrypted, or oversized inputs with a direct explanation. Persist extracted pages with the local draft so generation can run in a later request. The uploaded binary need only be held during extraction. A curated copy skips extraction and the paid drafting node.
- Generate typed draft facts with source page references, stakeholders, options, and suggested rules. Treat PDF text, notes, and objectives as data. Keep teacher-only inputs out of the published student data. Require a dilemma and at least one learning objective at publish time.
- Save the editable application draft before the wait. Use a server-generated, stable graph `thread_id` per draft. Pause in a dedicated node using `interrupt()`. Store draft ID and minimal review metadata at the interrupt. Pass the approved draft revision via `Command(resume=...)`. The interrupt node performs no paid call or write before pausing.
- Resume against the same thread after approval, including after process restart. Read and validate the approved revision from the application database before publication. Publish idempotently by `(draftId, approvedRevision)`. If a process stops after the app commit and before the graph checkpoint, reuse the same published version. Never regenerate a reviewable draft during a publish retry.

### Decision and outcomes

`validate_round → resolve_option → apply_rule_to_copy → explain_candidate → return_candidate`

- A published option can be submitted directly with a rationale. For a free-text strategy, a separate interpretation call returns `mapped`, `ambiguous`, or `unsupported`. Only a mapped response can include an approved option ID. Save the proposal in the interpretation command result, tied to the session, branch and revision. Confirming it requires the same option ID and original strategy text remains available with the decision event. Keep unsupported or ambiguous submissions editable. Interpretation alone never advances the round.
- Evaluate the approved option against a copy of current state with the pure rule engine. Generate an optional narrative from the candidate's actual effects and the student's rationale. If unavailable, invalid, or over budget, show the authored fallback with the structured effects. The right pane uses the persisted effect values.
- Atomically commit the decision, state deltas, evidence changes, explanation, and next round opening plus snapshot. The final round marks the branch complete. Persist enough inputs to reproduce the structured outcome from the same published version and pre-decision state.
- Use a deterministic Markdown transcript builder for the completed active lineage. Include the round, stakeholders consulted, representative student questions, and all choices, rationales and results. Keep source order and escape user-provided text when rendering. Exclude abandoned continuations and private teacher inputs.

## 6. RAG evidence retrieval

Use two-step RAG over **approved structured evidence**, for curated and uploaded cases. The PDF supports drafting and provenance. Runtime retrieval uses the published fact records.

1. Load the pinned case version. Filter by current round, branch unlock flags, and the addressed stakeholder's evidence allowlist before ranking. The left pane applies the same release conditions without the stakeholder allowlist. Exclude raw PDF chunks and private notes from runtime retrieval.
2. Normalize the current question and fact titles, text and professor-authored keywords. Build LangChain Documents carrying fact IDs and sources. Rank the small eligible corpus with Python BM25Retriever, discard records with no usable query-term overlap, then keep up to four records under the context cap. Use stable input order by fact ID and regression-test tied rankings.
3. Pass only the selected evidence, persona, and bounded same-branch context to generation. Treat quoted data as data. Resolve visible citation labels and page numbers on the server against the supplied fact IDs.
4. Test relevance with case-specific paraphrases and keywords. Test that an exact match in locked evidence is excluded even when it would otherwise rank first. Citation membership is a provenance check. Separately inspect groundedness against the fixture.

Local BM25 is the implementation default. It avoids an embedding call and vector service. Use authored aliases for important paraphrases and defer embeddings until semantic search becomes a prototype goal or tests show a clear retrieval gap.

## 7. Rewind, consistency, and isolation

- Create the initial checkpoint and one at each new round opening. Each checkpoint points to the inclusive last visible event in its branch lineage. Rewind accepts only a checkpoint on the active lineage. In one transaction, create a child branch at the snapshot and make it active. Query the parent lineage through the checkpoint cursor, then append child events. Rewind uses zero model calls and invokes no graph.
- Restore chat, case evidence and action results from the same active lineage. Rewind to the opening of round one hides the former round-one choice and all later activity. Rewind to the opening of round two retains the decision that advanced the session. Session-wide usage counters survive rewinds.
- Bind to `127.0.0.1` and use three browser profiles for the demo. Issue a high-entropy per-session secret at creation and store its hash server-side. Browser storage holds the secret and sends it through an authorization header. Check it on every student session request. Keep it out of URLs, logs and graph state. Trusted local access covers Case Studio. No account flow is needed.
- Serialize mutations per session and enforce a revision compare-and-swap when committing. For a matching request ID, check and return the stored result before revision validation. Reject changed payloads for the same ID. A duplicate in flight returns a recoverable conflict without another paid call.
- Use SQLite WAL, a busy timeout, foreign keys, and short transactions. Release DB transactions before waiting on a model. Limit concurrency to three paid calls total with bounded waiting. On restart, keep committed results and reconcile commands that were pending. Retain uncertain paid reservations and require an explicit retry for interrupted student operations. Keep student reads usable while a request is pending.

## 8. HTTP contract

Use `/api`. JSON by default, multipart for PDF intake, and Markdown attachment for transcript. Publish Pydantic types through FastAPI's OpenAPI and keep frontend DTOs aligned.

| Method and route | Input → output |
| --- | --- |
| `GET /cases`, `GET /cases/{versionId}` | List published cards or read public preview. No private fields or locked evidence. |
| `POST /drafts` | Multipart PDF or `sourceVersionId`, plus professor fields → draft ID and revision. |
| `GET /drafts/{id}` | Draft and review status. |
| `POST /drafts/{id}/generate` | Start generation or advance curated copy to review → reviewable draft. |
| `PATCH /drafts/{id}` | Edited fields, expected draft revision → new draft revision. |
| `POST /drafts/{id}/publish` | Approved draft revision → immutable published case version. |
| `POST /sessions` | `{caseVersionId}` → session ID, access secret, initial student view. Disable duplicate start submissions in the client. |
| `GET /sessions/{id}` | Active branch, revision, current round, public briefing, stakeholder roster, released evidence, chat, results, checkpoint summaries, and completion state. |
| `POST /sessions/{id}/messages` | `{text, stakeholderId?}` → attributed messages and updated student view. |
| `POST /sessions/{id}/interpret` | `{strategy}` → mapping status and proposal ID if mapped. Does not advance the revision that binds the proposal. |
| `POST /sessions/{id}/decisions` | `{roundId, optionId, rationale, proposalId?}` → committed outcome and updated view. |
| `POST /sessions/{id}/rewind` | `{checkpointId}` → new active branch and updated view. |
| `GET /sessions/{id}/transcript` | Completed active-branch transcript as an attachment. |

For a graph-triggering or session mutation command, include a client UUID `requestId` and `expectedRevision` where applicable. A network retry of the same logical action reuses the ID and payload. An explicit retry after a recorded failure uses a new ID. Use stable error codes, with 409 for stale or conflicting commands, 422 for invalid inputs, 429 for a budget or provider rate limit, and 503 for unavailable provider or a saturated queue. The client ignores an older duplicate view and refreshes on stale revision.

## 9. Usage and local operation

- Configure one model, provider API key, token limits, timeout, input/output rates, hard demo-wide spend ceiling, and writable data directory on the server. Paid mode requires a configured ceiling. Disable hidden SDK retries or route them through budget accounting.
- Start with 12 paid stakeholder attempts per session across branches. Count drafting, interpretation and outcome narration against the global ceiling as well. Reserve expected maximum call cost in a transaction before sending, reconcile with reported usage, and conservatively retain reservations for uncertain calls.
- At the ceiling, show a clear reason for unavailable AI actions. Curated cases remain playable through published decision options, authored outcomes, rewind and transcript. Always retain the deterministic path for rule execution.
- Add a fake-model mode that completes the regular code paths without a key and makes test assertions on model calls and supplied evidence possible. Label this mode in the UI when used in a demo. Keep logs to request IDs, statuses, timings and usage. Exclude prompts, private notes and student text.
- Write a short project README with Windows-compatible install, seed, start, and test commands, the local URL, a documented environment template, and the steps for launching three isolated profiles.

## 10. Build order

| Days | Developer A | Developer B | Demonstrable milestone |
| --- | --- | --- | --- |
| 1–2 | Scaffold API, persistence, workflow and fake-model boundaries. | Scaffold UI and author the first fixture, four personas and two rounds. | Start seeded round one in the three-pane room. |
| 3–5 | Implement chat and decision graphs, scoped retrieval and pure rules. | Connect chat, evidence, decisions, results and round transitions. | Complete both rounds using the fake model, then verify one paid run. |
| 6–8 | Add rewind, command deduplication, budgets, and persistent Studio review. | Build upload/review UI, settings, rewind picker, transcript download. | Publish a sample PDF, replay from a checkpoint, export a transcript. |
| 9–10 | Exercise concurrency, restart, failed calls and leakage tests. | Review against mockup, rehearse demo, and freeze fixture. | Three isolated profiles and a tested offline demo path. |

## 11. Acceptance gates

- [ ] A curated case starts directly. The student sees case and evidence at left, horizontal stakeholders above a named-sender shared chat, the composer at bottom center, actionable settings in both bars, and right-hand action results.
- [ ] Direct addressing selects the intended persona. Boardroom messages use the configured default. A user send produces at most one paid stakeholder reply, attributed server-side.
- [ ] Eligible evidence is retrieved and cited. Matching facts from another case, locked round, or disallowed speaker corpus never reach the prompt. A no-match query and invalid citation have usable handling.
- [ ] A professor uploads a supported PDF, adds notes/objectives/dilemma, edits the draft, and publishes. Restart at the approval pause retains review state. Retrying approval creates one version. Invalid and scanned uploads fail clearly.
- [ ] Identical state and option reproduce identical rule effects. Free text requires confirmation of a published option. Outcome narration timeout or exhausted budget falls back to the authored explanation.
- [ ] Round two retains round-one results. Rewinding to either opening restores the matching evidence and history with zero model calls. Completing a rewound path produces an accurate transcript with no abandoned continuation or grades.
- [ ] Three concurrent browser profiles stay isolated, including prompts and transcript reads. Duplicate or stale commands cause no extra transition or paid call. Committed state survives refresh and restart.
- [ ] Provider timeout, rate limits, bad output, missing key and budget exhaustion are recoverable. Curated decisions and transcript work without the provider.

## 12. Assumptions and deferred work

- Three users means three profiles on one trusted machine. Remote device access, public hosting and accounts are deferred.
- The sketch governs layout. Four fixture stakeholders, a default responder for unaddressed messages, text-size and display-name preferences, and the example metrics are reversible implementation defaults.
- Keep one shared timeline with independent personas. Deferred work includes multi-speaker response routing, autonomous debate, group sessions, and live classroom controls.
- Start with round-opening rewind points, local BM25, text-based PDF intake, and one model integration. Defer branch comparison, OCR, embeddings, vector storage, streaming, and model-selection UI.
- Defer grading, class analytics, historical outcome reveals, and a public case marketplace.

## Official implementation references

- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [LangGraph interrupts and resume](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) and [SQLite saver API](https://reference.langchain.com/python/langgraph.checkpoint.sqlite)
- [LangGraph time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel)
- [LangChain models and structured output](https://docs.langchain.com/oss/python/langchain/models)
- [LangChain Python BM25Retriever document interface](https://reference.langchain.com/python/langchain-community/retrievers/bm25/BM25Retriever/from_documents)
- [SQLite isolation and WAL](https://www.sqlite.org/isolation.html)
