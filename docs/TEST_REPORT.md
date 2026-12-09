# Nirnay verification · 9 December 2026

## Automated checks

| Check | Observed result |
| --- | --- |
| Clean macOS workspace | Installed backend and frontend dependencies from the lockfiles in a new temporary copy. No existing dependency directories or database were copied. |
| Backend suite | 111 tests passed in fake-model mode, including mocked provider calls. Dependency deprecation warnings were emitted. |
| Production build | TypeScript and Vite build passed with locked dependencies. |
| Single origin | FastAPI served the built app, bundled assets, and API through a single loopback origin. |
| Student API | Tested cited chat, model-error handling, deterministic round advancement, strategy confirmation, authenticated transcript, and both rewind points with active-lineage export. |
| Case Studio API | Tested text PDF intake, unsupported PDFs, page provenance, draft edits, restart at review, publication recovery after a simulated write failure, duplicate approval, and version pinning. Curated copies bypassed generation. |
| Consistency | Tests covered isolation, command replay, changed payloads, stale and competing commands, restart recovery, and rollback. |
| Model usage | Tests covered reservations, reconciliation, uncertain charges across restart, the global concurrency limit, the per-session attempt limit, and deterministic operation with no provider key. |

## Browser walkthrough

- **Chrome Incognito.** Started the curated case from the Stitch catalog, opened a cited Operations exhibit, committed the second shift, and saw capacity +12% and waitlist −4 weeks. Mapped free text in round two, confirmed the option, and downloaded the 1,016-byte Markdown transcript. Rewound to Market response and verified one decision remained.
- **Case Studio in Chrome.** Generated a curated copy, changed its title, saved revision 2, approved publication, and played the new case. The PDF path also passed end-to-end API tests.
- **PDF authoring in Firefox.** Selected a synthetic PDF through the native file picker, saved intake, confirmed the generation disclosure, and generated a draft in fake-model mode. The draft preserved the source on page 1. Renamed it, saved and reloaded revision 2, approved publication, and opened the published case as a student. Verified the released exhibit, both settings menus, and display-name persistence after reload.
- **Isolation.** Opened concurrent sessions in Chrome Incognito, Firefox, and Safari Private Browsing. Submitted a Finance question in Safari and confirmed the Firefox session stayed empty after reload.

## Outstanding sign-off

Peer review, clean setup on a second device, an external learner and faculty playtest, and a paired competition rehearsal remain pending. Live paid-provider verification was not run. No release tag was created.
