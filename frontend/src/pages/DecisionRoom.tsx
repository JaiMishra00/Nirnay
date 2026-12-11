import RewindDialog from "../components/RewindDialog";
import { useEffect, useRef, useState } from "react";
import { ApiError, isScripted } from "../api/client";
import { getModelStatus, sendMessage, type SendMessageRequest } from "../api/messages";
import { getSession, readSessionAccess } from "../api/sessions";
import ActionResults from "../components/ActionResults";
import BoardroomChat from "../components/BoardroomChat";
import CaseBrief from "../components/CaseBrief";
import ChatComposer, { MYSELF, type ChatSubmitLabel } from "../components/ChatComposer";
import CompletionPanel from "../components/CompletionPanel";
import DecisionForm from "../components/DecisionForm";
import StakeholderCards from "../components/StakeholderCards";
import SessionNotes, { useSessionNotes } from "../components/SessionNotes";
import type { ModelMode, SessionAccess, StudentView } from "../types/session";

function usePreference(key: string, fallback: string) {
  const [value, setValue] = useState(() => {
    try {
      return window.localStorage.getItem(key) ?? fallback;
    } catch {
      return fallback;
    }
  });
  const [saveFailed, setSaveFailed] = useState(false);
  return {
    value,
    saveFailed,
    update(nextValue: string) {
      setValue(nextValue);
      try {
        window.localStorage.setItem(key, nextValue);
        setSaveFailed(false);
      } catch {
        setSaveFailed(true);
      }
    },
  };
}

interface ChatIssue {
  message: string;
  retry?: SendMessageRequest;
  refresh?: true;
}

function useChat(view: StudentView, onViewChange: (view: StudentView) => void) {
  const [recipientId, setRecipientId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [issue, setIssue] = useState<ChatIssue>();
  const [pending, setPending] = useState(false);
  const [modelMode, setModelMode] = useState<ModelMode>();
  const inFlight = useRef<AbortController>(null);

  useEffect(() => {
    const controller = new AbortController();
    void getModelStatus(AbortSignal.any([controller.signal, AbortSignal.timeout(5000)])).then(
      ({ mode }) => {
        if (!controller.signal.aborted) setModelMode(mode);
      },
      () => {},
    );
    return () => {
      controller.abort();
      inFlight.current?.abort();
    };
  }, []);

  const text = draft.trim();
  const retry = issue?.retry;
  const retryCurrentDraft = retry?.text === text && retry.stakeholderId === recipientId ? retry : undefined;
  const submitLabel: ChatSubmitLabel = issue?.refresh ? "Refresh session" : retryCurrentDraft ? "Retry send" : "Send";

  async function submit(discuss = false) {
    if (inFlight.current || view.status !== "active" || (!text && !issue?.refresh)) return;
    const access = readSessionAccess();
    if (access?.sessionId !== view.sessionId) {
      setIssue({ message: "This session is no longer active in this browser. Reopen it from the Case Library." });
      return;
    }

    const controller = new AbortController();
    inFlight.current = controller;
    setPending(true);
    setIssue(undefined);

    async function refreshSession(access: SessionAccess) {
      try {
        const refreshed = await getSession(access, AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]));
        if (controller.signal.aborted) return;
        onViewChange(refreshed);
        setIssue({ message: "The session changed. Review the updated conversation before sending again." });
      } catch (error) {
        if (controller.signal.aborted) return;
        setIssue({
          message: error instanceof ApiError && error.status === 401
            ? error.message
            : "Could not refresh the session. Try refreshing again before sending.",
          refresh: true,
        });
      }
    }

    try {
      if (issue?.refresh) {
        await refreshSession(access);
        return;
      }

      const message = retryCurrentDraft ?? {
        requestId: crypto.randomUUID(), expectedRevision: view.revision, text, stakeholderId: recipientId, discuss,
      };
      try {
        // Local model metadata and generation can each take up to 120 seconds per stakeholder.
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(message.discuss ? 500000 : 250000)]);
        const { view: confirmed } = await sendMessage(access, message, signal);
        if (controller.signal.aborted) return;
        onViewChange(confirmed);
        setDraft("");
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.code === "stale_revision") {
          await refreshSession(access);
        } else if (error instanceof ApiError && error.code === "command_pending") {
          setIssue({ message: "The previous send is still in progress. Retry to check its outcome.", retry: message });
        } else if (!(error instanceof ApiError) || (error.status >= 500 && !error.code)) {
          setIssue({ message: "Could not confirm the send. Retry the same message to check its outcome.", retry: message });
        } else {
          setIssue({ message: error.code ? error.message : "Could not send the message. Try again." });
        }
      }
    } finally {
      inFlight.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return { recipientId, setRecipientId, draft, setDraft, pending, modelMode, submit, submitLabel, error: issue?.message,
    clear() { setRecipientId(null); setDraft(""); setIssue(undefined); } };
}

function Room({ view, focusHeading, onViewChange }: {
  view: StudentView;
  focusHeading: boolean;
  onViewChange: (view: StudentView) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const chat = useChat(view, onViewChange);
  const [showResults, setShowResults] = useState(false);
  const [boardroomTab, setBoardroomTab] = useState<"chat" | "people" | "notes" | "activity">("chat");
  const [rewindOpen, setRewindOpen] = useState(false);
  const textSize = usePreference("decision-room.text-size", "standard");
  const displayName = usePreference(`decision-room.display-name.${view.sessionId}`, "");
  const notes = useSessionNotes(view.sessionId);
  const isNote = chat.recipientId === MYSELF;

  async function submitComposer(discuss = false) {
    if (!isNote) {
      await chat.submit(discuss);
    } else if (chat.draft.trim() && await notes.append(chat.draft.trim())) {
      chat.clear();
      setBoardroomTab("notes");
    } else if (!notes.pending) {
      setBoardroomTab("notes");
    }
  }

  useEffect(() => {
    if (focusHeading) heading.current?.focus();
  }, [focusHeading]);

  return (
    <main className={`room-layout${textSize.value === "large" ? " room-large-text" : ""}`}>
      <header className="room-heading">
        <div>
          <p className="round-label" role="status">
            {view.status === "completed" ? "Case complete" : view.currentRound.title}
          </p>
          <h1 ref={heading} tabIndex={-1}>{view.title}</h1>
        </div>
        <details className="settings">
          <summary>User settings</summary>
          <div className="settings-content">
            <label htmlFor="text-size">Room text size</label>
            <select id="text-size" value={textSize.value} onChange={(event) => textSize.update(event.target.value)}>
              <option value="standard">Standard</option>
              <option value="large">Large</option>
            </select>
            {textSize.saveFailed && <p role="status">Browser storage is unavailable.</p>}
          </div>
        </details>
      </header>
      <div className="room-columns">
        <div className="room-pane boardroom-pane">
          <div className="panel-bar workspace-tabs">
            <div className="panel-switches" aria-label="Boardroom views">
              <button type="button" aria-pressed={boardroomTab === "chat"} onClick={() => setBoardroomTab("chat")}>Boardroom</button>
              <button type="button" aria-pressed={boardroomTab === "people"} onClick={() => setBoardroomTab("people")}>Stakeholders</button>
              <button type="button" aria-pressed={boardroomTab === "notes"} onClick={() => setBoardroomTab("notes")}>My notes</button>
              <button type="button" aria-pressed={boardroomTab === "activity"} onClick={() => setBoardroomTab("activity")}>Activity log</button>
            </div>
          </div>
          {boardroomTab === "notes" && <SessionNotes notes={notes} />}
          {boardroomTab === "activity" && <section className="pane-body" aria-label="Simulation activity">
            <h2>Activity log</h2>
            <p className="muted">Questions, decisions, and rewinds in this simulation.</p>
            {view.activity?.length ? <ol className="activity-list">{view.activity.map((event, index) =>
              <li key={`${event.timestamp}:${index}`}>
                <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleString()}</time>
                <span>{event.roundTitle} · {event.action}{event.active === false ? " · Previous attempt" : ""}</span>
              </li>)}</ol> : <p className="muted">No activity yet.</p>}
            <button disabled={chat.pending || view.checkpoints.length === 0} onClick={() => setRewindOpen(true)}>Rewind</button>
          </section>}
          {boardroomTab === "people" && <StakeholderCards stakeholders={view.stakeholders} recipientId={chat.recipientId}
              onRecipientChange={(id) => { chat.setRecipientId(id); setBoardroomTab("chat"); }} />
          }
          {boardroomTab === "chat" && (
              <BoardroomChat key={view.activeBranchId} studentName={displayName.value.trim()} messages={view.chat}
                releasedEvidence={view.releasedEvidence} modelMode={chat.modelMode}>
                <ChatComposer stakeholders={view.stakeholders} recipientId={chat.recipientId}
                  onRecipientChange={chat.setRecipientId} draft={chat.draft} onDraftChange={chat.setDraft}
                  onSubmit={() => void submitComposer()} submitLabel={isNote ? "Save note" : chat.submitLabel}
                  onDiscuss={!isNote && chat.submitLabel === "Send" && view.stakeholders.length > 1
                    ? () => void submitComposer(true) : undefined}
                  pending={chat.pending || notes.pending} completed={view.status === "completed"} error={isNote ? notes.error : chat.error} />
              </BoardroomChat>
          )}
        </div>
        <div className="case-workspace">
          <CaseBrief brief={view.brief} publicDilemma={view.publicDilemma}
            currentRound={view.currentRound} releasedEvidence={view.releasedEvidence} status={view.status} />
          <section className="room-pane results-pane" aria-labelledby="decision-workspace-heading">
            <div className="panel-bar">
              <h2 id="decision-workspace-heading">Decision workspace</h2>
              <div className="panel-switches" aria-label="Decision workspace views">
                {view.status === "active" && <button type="button" aria-pressed={!showResults}
                  onClick={() => setShowResults(false)}>Decision</button>}
                <button type="button" aria-pressed={showResults || view.status === "completed"}
                  onClick={() => setShowResults(true)}>Consequences <span className="mono">{view.results.length}</span></button>
              </div>
            </div>
            <div className="pane-body">
              {(showResults || view.status === "completed") && <ActionResults results={view.results} />}
              {view.status === "active" && (
                <fieldset hidden={showResults} className="decision-fields" disabled={chat.pending}>
                  <legend>Commit a decision</legend>
                  <DecisionForm key={`${view.activeBranchId}:${view.currentRound.id}`} view={view}
                    onViewChange={onViewChange} onClose={() => setShowResults(true)} />
                </fieldset>
              )}
              {view.status === "completed" && <CompletionPanel sessionId={view.sessionId} />}
            </div>
          </section>
        </div>
      </div>
      <footer className="room-footer">
        <details className="settings">
          <summary>Session settings</summary>
          <div className="settings-content">
            <label htmlFor="display-name">Display name preference</label>
            <input id="display-name" value={displayName.value} maxLength={80}
              onChange={(event) => displayName.update(event.target.value)} />
            {displayName.saveFailed && <p role="status">Browser storage is unavailable.</p>}
          </div>
        </details>
        <div className="button-row room-actions">
              <span className="muted">{isScripted() ? "Progress saved for this demo" : "Progress saved automatically"}</span>
          <button disabled={chat.pending || view.checkpoints.length === 0}
            onClick={() => setRewindOpen(true)}>Rewind</button>
        </div>
      </footer>
      {rewindOpen && <RewindDialog view={view} onViewChange={(updated) => {
        onViewChange(updated);
        chat.clear();
        setShowResults(false);
      }} onClose={() => setRewindOpen(false)} />}
    </main>
  );
}

type RoomState =
  | { status: "loading" }
  | { status: "missing" }
  | { status: "unavailable" }
  | { status: "error" }
  | { status: "ready"; view: StudentView };

export default function DecisionRoom({ initialView }: { initialView: StudentView | null }) {
  const [state, setState] = useState<RoomState>(
    initialView ? { status: "ready", view: initialView } : { status: "loading" },
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (initialView) return;
    const access = readSessionAccess();
    if (!access) {
      setState({ status: "missing" });
      return;
    }
    const controller = new AbortController();
    void getSession(access, controller.signal).then(
      (view) => {
        if (!controller.signal.aborted) setState({ status: "ready", view });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        const unavailable = error instanceof ApiError && [401, 403, 404].includes(error.status);
        setState({ status: unavailable ? "unavailable" : "error" });
      },
    );
    return () => controller.abort();
  }, [attempt, initialView]);

  if (state.status === "ready") {
    return <Room key={state.view.sessionId} view={state.view} focusHeading={initialView !== null}
      onViewChange={(view) => setState((current) => {
        if (current.status !== "ready" || current.view.sessionId !== view.sessionId ||
            current.view.revision > view.revision) return current;
        return { status: "ready", view };
      })} />;
  }

  return (
    <main className="page">
      <h1>Decision Room</h1>
      <div className="empty-state">
        {state.status === "loading" ? <p role="status">Restoring your session…</p> : <>
          {state.status === "missing" && <p>No saved session was found in this browser.</p>}
          {state.status === "unavailable" && <p role="alert">This saved session is no longer accessible.</p>}
          {state.status === "error" && <p role="alert">Could not restore your session. Check the API connection.</p>}
          <div className="button-row">
            <a href="/">Back to Case Library</a>
            {state.status === "error" && <button onClick={() => {
              setState({ status: "loading" });
              setAttempt((previous) => previous + 1);
            }}>Retry</button>}
          </div>
        </>}
      </div>
    </main>
  );
}
