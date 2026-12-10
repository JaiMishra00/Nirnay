import { useEffect, useRef, useState } from "react";
import { getAssignments, getSavedSimulations, type Account, type ClassAssignment, type SavedSimulation } from "../api/accounts";
import { getCasePreview, listCases, type CaseCard, type CasePreview } from "../api/cases";
import { claimGuestSession, getSession, guestSessions, roomUrl, saveSessionAccess, startSession } from "../api/sessions";
import type { SessionAccess, StudentView } from "../types/session";

export default function CaseLibrary({ account, onStart }: { account: Account | null; onStart: (view: StudentView) => void }) {
  const [cases, setCases] = useState<CaseCard[]>();
  const [listAttempt, setListAttempt] = useState(0);
  const [listError, setListError] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");
  const [preview, setPreview] = useState<CasePreview>();
  const [previewError, setPreviewError] = useState(false);
  const [previewAttempt, setPreviewAttempt] = useState(0);
  const [saved, setSaved] = useState<SavedSimulation[]>([]);
  const [guests, setGuests] = useState<{ access: SessionAccess; view: StudentView }[]>([]);
  const [savedError, setSavedError] = useState(false);
  const [loadingSaved, setLoadingSaved] = useState(true);
  const [savedAttempt, setSavedAttempt] = useState(0);
  const [claimingId, setClaimingId] = useState("");
  const [assignments, setAssignments] = useState<ClassAssignment[]>();
  const [assignmentError, setAssignmentError] = useState(false);
  const [assignmentAttempt, setAssignmentAttempt] = useState(0);
  const [startingId, setStartingId] = useState("");
  const [startError, setStartError] = useState("");
  const startPending = useRef(false);
  const filtered = cases?.filter((card) => card.title.toLowerCase().includes(query.trim().toLowerCase()));
  const dossierId = filtered?.some((card) => card.caseVersionId === selected)
    ? selected : filtered?.[0]?.caseVersionId;
  const dossier = filtered?.find((item) => item.caseVersionId === dossierId);

  useEffect(() => {
    const controller = new AbortController();
    void listCases(controller.signal).then(
      (cards) => { if (!controller.signal.aborted) setCases(cards); },
      () => { if (!controller.signal.aborted) setListError(true); },
    );
    return () => controller.abort();
  }, [listAttempt]);

  useEffect(() => {
    const controller = new AbortController();
    setLoadingSaved(true);
    setSavedError(false);
    void Promise.all([
      account ? getSavedSimulations(controller.signal) : Promise.resolve([]),
      Promise.all(guestSessions().map(async (access) => {
        try { return { access, view: await getSession(access, controller.signal) }; }
        catch { return null; }
      })),
    ]).then(([simulations, browserSessions]) => {
      if (controller.signal.aborted) return;
      setSaved(simulations);
      setGuests(browserSessions.filter((session) => session !== null).filter((session) =>
        !simulations.some((item) => item.sessionId === session.view.sessionId)));
    }, () => { if (!controller.signal.aborted) setSavedError(true); }).finally(() => {
      if (!controller.signal.aborted) setLoadingSaved(false);
    });
    return () => controller.abort();
  }, [account, savedAttempt]);

  useEffect(() => {
    setPreview(undefined);
    setPreviewError(false);
    if (!dossierId) return;
    const controller = new AbortController();
    void getCasePreview(dossierId, controller.signal).then(
      (card) => { if (!controller.signal.aborted) setPreview(card); },
      () => { if (!controller.signal.aborted) setPreviewError(true); },
    );
    return () => controller.abort();
  }, [dossierId, previewAttempt]);

  useEffect(() => {
    if (account?.role !== "student") return;
    const controller = new AbortController();
    setAssignmentError(false);
    void getAssignments(controller.signal).then(
      (items) => { if (!controller.signal.aborted) setAssignments(items); },
      () => { if (!controller.signal.aborted) setAssignmentError(true); },
    );
    return () => controller.abort();
  }, [account, assignmentAttempt]);

  async function start(caseVersionId: string, assignmentId?: string) {
    if (startPending.current) return;
    startPending.current = true;
    setStartingId(assignmentId ?? caseVersionId);
    setStartError("");
    try {
      const session = await startSession(caseVersionId, assignmentId);
      if (!account) saveSessionAccess(session);
      onStart(session.view);
    } catch {
      setStartError("Could not start the case. Check the API connection and browser storage.");
    } finally {
      startPending.current = false;
      setStartingId("");
    }
  }

  const attempts = [
    ...saved,
    ...guests.map(({ view }) => ({ sessionId: view.sessionId, caseVersionId: view.caseVersionId, title: view.title,
      roundTitle: view.currentRound.title, status: view.status, decisions: view.results.length })),
  ];
  const attemptFor = (caseVersionId: string) => attempts.find((attempt) => attempt.caseVersionId === caseVersionId);
  const dossierAttempt = dossier && attemptFor(dossier.caseVersionId);
  const resumeLabel = (status: string) => status === "completed" ? "Review simulation" : "Resume simulation";

  async function claim(access: SessionAccess) {
    setClaimingId(access.sessionId);
    setStartError("");
    try {
      await claimGuestSession(access);
      setSavedAttempt((value) => value + 1);
    } catch (error) {
      setStartError(error instanceof Error ? error.message : "Could not link the saved simulation.");
    } finally {
      setClaimingId("");
    }
  }

  return (
    <main className="page">
      <div className="library-heading">
        <div><h1>Case Library</h1><p className="muted">Browse published decision simulations.</p></div>
        {account?.role === "professor" && <a className="button-link" href="/classroom">View class progress</a>}
      </div>
      {account?.role === "student" && <section className="library-panel" aria-label="Class assignments">
        <div className="panel-bar"><h2>Class assignments</h2></div>
        <div className="dossier-body">
          {assignmentError ? <p role="alert">Could not load assignments. <button
            onClick={() => setAssignmentAttempt((value) => value + 1)}>Retry</button></p> :
            !assignments ? <p role="status">Loading assignments…</p> :
              assignments.length === 0 ? <p>No cases assigned yet.</p> :
                <ul>{assignments.map((assignment) => <li key={assignment.id}>
                  <span>{assignment.title} </span>
                  {assignment.sessionId ?
                    <a className="button-link" href={roomUrl(assignment.sessionId)}>{resumeLabel(assignment.status ?? "active")}</a> :
                    <button disabled={Boolean(startingId)}
                      onClick={() => void start(assignment.caseVersionId, assignment.id)}>
                      {startingId === assignment.id ? "Starting…" : "Start assignment"}
                    </button>}
                </li>)}</ul>}
        </div>
      </section>}
      {savedError && <p role="alert">Could not load saved simulations. <button onClick={() => setSavedAttempt((value) => value + 1)}>Retry</button></p>}
      {attempts.map((attempt) => (
        <section className="active-session" aria-label="Saved simulation" key={attempt.sessionId}>
          <div>
            <p className="round-label">{attempt.status === "completed" ? "Completed simulation" : "Saved simulation"}</p>
            <h2>{attempt.title}</h2>
            <p className="muted">{attempt.roundTitle} · {attempt.decisions} decisions recorded</p>
          </div>
          <div className="button-row">
            <a className="button-link primary-button" href={roomUrl(attempt.sessionId)}>{resumeLabel(attempt.status)}</a>
            {account && guests.filter(({ access }) => access.sessionId === attempt.sessionId).map(({ access }) =>
              <button key={access.sessionId} disabled={Boolean(claimingId)} onClick={() => void claim(access)}>Save to my account</button>)}
          </div>
        </section>
      ))}
      {startError && <p role="alert">{startError}</p>}
      <div className="library-workspace">
        <section className="library-panel" aria-labelledby="catalog-heading">
          <div className="panel-bar">
            <h2 id="catalog-heading">Case catalog</h2>
            <input type="search" aria-label="Search cases" placeholder="Search cases" value={query}
              onChange={(event) => setQuery(event.target.value)} />
          </div>
          {listError ? (
            <div className="dossier-body">
              <p role="alert">Could not load published cases.</p>
              <button onClick={() => { setListError(false); setListAttempt((attempt) => attempt + 1); }}>Retry</button>
            </div>
          ) : !filtered ? <p className="dossier-body muted" role="status">Loading cases…</p> :
            filtered.length === 0 ? <p className="dossier-body muted">{query ? "No matching cases." : "No cases have been published."}</p> : (
              <div className="catalog-scroll">
                <table className="catalog-table">
                  <thead><tr><th scope="col">Case</th><th scope="col">Session status</th><th scope="col">Action</th></tr></thead>
                  <tbody>
                    {filtered.map((card) => {
                      const attempt = attemptFor(card.caseVersionId);
                      return (
                      <tr key={card.caseVersionId} data-selected={card.caseVersionId === dossierId}>
                        <td><button className="catalog-case" aria-pressed={card.caseVersionId === dossierId}
                          onClick={() => setSelected(card.caseVersionId)}>{card.title}</button></td>
                        <td className="muted">{attempt ? attempt.status === "completed" ? "Completed" : "In progress" : "Available"}</td>
                        <td>{attempt ? <a className="button-link" href={roomUrl(attempt.sessionId)}>{resumeLabel(attempt.status)}</a> :
                          <button disabled={Boolean(startingId) || loadingSaved || savedError} onClick={() => void start(card.caseVersionId)}>
                          {startingId === card.caseVersionId ? "Starting…" : "Start case"}
                        </button>}</td>
                      </tr>
                    ); })}
                  </tbody>
                </table>
              </div>
            )}
        </section>
        <section className="library-panel" aria-labelledby="dossier-heading">
          <div className="panel-bar"><h2 id="dossier-heading">Case dossier</h2></div>
          <div className="dossier-body">
            {dossier ? <>
              <h2>{dossier.title}</h2>
              <p>{dossier.brief}</p>
              {preview && preview.caseVersionId === dossierId ? <><h3>Decision dilemma</h3><p>{preview.publicDilemma}</p></> :
                previewError ? <p role="alert">Preview unavailable. <button onClick={() => setPreviewAttempt((attempt) => attempt + 1)}>Retry preview</button></p> :
                  <p className="muted" role="status">Loading dossier…</p>}
              {dossierAttempt ? <a className="button-link primary-button" href={roomUrl(dossierAttempt.sessionId)}>
                {resumeLabel(dossierAttempt.status)}</a> :
              <button className="primary-button" disabled={Boolean(startingId) || loadingSaved || savedError} onClick={() => void start(dossier.caseVersionId)}>
                {startingId === dossier.caseVersionId ? "Starting…" : "Start simulation"}
              </button>}
            </> : <p className="muted">Select a case to review its brief and dilemma.</p>}
          </div>
        </section>
      </div>
    </main>
  );
}
