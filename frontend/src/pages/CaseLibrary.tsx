import { useEffect, useRef, useState } from "react";
import { getCasePreview, listCases, type CaseCard, type CasePreview } from "../api/cases";
import { saveSessionAccess, startSession } from "../api/sessions";
import type { StudentView } from "../types/session";

type LoadState<T> =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; data: T };

export default function CaseLibrary({ onStart }: { onStart: (view: StudentView) => void }) {
  const [cases, setCases] = useState<LoadState<CaseCard[]>>({ status: "loading" });
  const [listAttempt, setListAttempt] = useState(0);
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [preview, setPreview] = useState<LoadState<CasePreview>>({ status: "loading" });
  const [previewAttempt, setPreviewAttempt] = useState(0);
  const startPending = useRef(false);
  const [startingId, setStartingId] = useState<string | null>(null);
  const [startError, setStartError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void listCases(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setCases({ status: "ready", data });
      },
      () => {
        if (!controller.signal.aborted) setCases({ status: "error" });
      },
    );
    return () => controller.abort();
  }, [listAttempt]);

  useEffect(() => {
    if (!previewId) return;
    const controller = new AbortController();
    void getCasePreview(previewId, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setPreview({ status: "ready", data });
      },
      () => {
        if (!controller.signal.aborted) setPreview({ status: "error" });
      },
    );
    return () => controller.abort();
  }, [previewId, previewAttempt]);

  async function start(caseVersionId: string) {
    if (startPending.current) return;
    startPending.current = true;
    setStartingId(caseVersionId);
    setStartError("");
    try {
      const session = await startSession(caseVersionId);
      saveSessionAccess(session);
      onStart(session.view);
    } catch {
      setStartError("Could not open a session. Check the API connection and allow browser storage, then try again.");
    } finally {
      startPending.current = false;
      setStartingId(null);
    }
  }

  return (
    <main className="page">
      <h1>Case Library</h1>
      {cases.status === "loading" && <p className="empty-state" role="status">Loading published cases…</p>}
      {cases.status === "error" && (
        <div className="empty-state">
          <p role="alert">Could not load published cases. Check that the case API is running.</p>
          <button onClick={() => {
            setCases({ status: "loading" });
            setListAttempt((attempt) => attempt + 1);
          }}>Retry</button>
        </div>
      )}
      {cases.status === "ready" && cases.data.length === 0 && (
        <p className="empty-state">No cases have been published yet.</p>
      )}
      {startError && <p role="alert" className="notice">{startError}</p>}
      {cases.status === "ready" && cases.data.length > 0 && (
        <div className="case-list">
          {cases.data.map((card, index) => (
            <article className="case-card" key={card.caseVersionId}>
              <h2>{card.title}</h2>
              <p>{card.brief}</p>
              <div className="button-row">
                <button className="primary-button" disabled={startingId !== null}
                  onClick={() => void start(card.caseVersionId)}>
                  {startingId === card.caseVersionId ? "Starting…" : "Start case"}
                </button>
                <button aria-expanded={previewId === card.caseVersionId}
                  aria-controls={previewId === card.caseVersionId ? `case-preview-${index}` : undefined}
                  onClick={() => {
                    setPreview({ status: "loading" });
                    setPreviewId(previewId === card.caseVersionId ? null : card.caseVersionId);
                  }}>
                  {previewId === card.caseVersionId ? "Close preview" : "Preview case"}
                </button>
              </div>
              {previewId === card.caseVersionId && (
                <section id={`case-preview-${index}`} className="case-preview" aria-label={`${card.title} preview`}>
                  {preview.status === "loading" && <p role="status">Loading preview…</p>}
                  {preview.status === "error" && <>
                    <p role="alert">Could not load the case preview.</p>
                    <button onClick={() => {
                      setPreview({ status: "loading" });
                      setPreviewAttempt((attempt) => attempt + 1);
                    }}>Retry preview</button>
                  </>}
                  {preview.status === "ready" && <>
                    <h3>Decision dilemma</h3>
                    <p>{preview.data.publicDilemma}</p>
                  </>}
                </section>
              )}
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
