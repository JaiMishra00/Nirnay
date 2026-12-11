# Nirnay architecture

The React app uses relative `/api` requests. Vite proxies them to FastAPI during development. In the production build, the same FastAPI worker serves the app at `/`, `/room`, and `/studio`, alongside the API and bundled assets.

## Student room

1. The Case Library reads published case previews. Starting a session pins the selected immutable case version. The browser stores the access secret and sends it as a Bearer credential. SQLite stores its hash.
2. FastAPI reads the active branch and its session revision from one snapshot. Each branch points to a parent round checkpoint. The timeline includes each ancestor branch only through the inclusive checkpoint cursor. The student projection exposes released evidence and visible events.
3. Chat filters pinned evidence by round and stakeholder permissions, ranks it with BM25, and validates the model's exhibit selections. An optional discussion adds one eligible stakeholder who can propose support or a challenge. Each model sees bounded, permission-filtered conversation context. The server renders approved exhibits and fixed questions, and commits the whole turn under one revision.
4. A decision uses deterministic rules to calculate effects. The model can match free text to an existing option or narrate calculated effects. Only an explicit decision command can commit. The decision event, next round snapshot, and revision commit together.
5. Rewind creates a child branch at an existing round opening in one transaction. Chat, results, evidence, and transcript then follow that active lineage. The previous branch remains in local storage.

## Case Studio

A multipart form sends a supported text PDF or a published source version ID. The server keeps extracted page text and professor inputs in the local draft. A curated copy proceeds from the published record. A PDF uses the fake or budgeted provider to propose a typed case. The graph saves the candidate before pausing in a separate SQLite checkpoint database. Review edits are revision-aware. On approve, the graph reads the saved revision and publishes one immutable version. If publication commits before the graph checkpoint, retry returns the existing version.

## Consistency and model calls

SQLite keeps command IDs, payload hashes, and recorded results. A matching request replays before revision validation. Competing writes to one session or draft get a recoverable conflict while reads remain available. Startup marks interrupted commands failed and unresolved budget reservations uncertain. Student state changes are committed with their command result.

The model adapter uses one provider and disables SDK retries. A server-wide queue permits up to three paid calls and waits at most two seconds for a slot. A transactional reservation checks the global ceiling and the 12-attempt stakeholder limit per student session across rewinds. Missing call usage retains the reserved amount. Curated choices and authored explanations work without provider access.

Ollama mode calls the loopback API with a Pydantic JSON schema and validates the returned data. It verifies model metadata before forwarding prompts and keeps one generation request active at a time. Local requests skip paid reservations.

## Classroom and saved progress

Local accounts attach simulations to the signed-in user. Guest sessions retain their existing access until the user chooses to link one to an account. Class progress uses student enrollment and session ownership to scope professor access. It reads event metadata from all attempts and labels events on the active lineage. Students see activity milestones from their current timeline and markers for rewinds, while private notes are saved independently of branches.

## Interface

The React app adapts the uploaded Stitch catalog and executive workspace. It uses the supplied dark palette, split catalog and case dossier, and boardroom alongside stacked case intelligence and decision panes. The case text, dossier, evidence, consequences, and case status come from the API. Local preferences and notes stay in the browser.
