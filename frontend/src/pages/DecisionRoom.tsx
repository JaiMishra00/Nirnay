import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { getSession, readSessionAccess } from "../api/sessions";
import ActionResults from "../components/ActionResults";
import BoardroomChat from "../components/BoardroomChat";
import CaseBrief from "../components/CaseBrief";
import StakeholderCards from "../components/StakeholderCards";
import type { StudentView } from "../types/session";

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

function Room({ view, focusHeading }: { view: StudentView; focusHeading: boolean }) {
  const heading = useRef<HTMLHeadingElement>(null);
  const textSize = usePreference("decision-room.text-size", "standard");
  const displayName = usePreference(`decision-room.display-name.${view.sessionId}`, "");

  useEffect(() => {
    if (focusHeading) heading.current?.focus();
  }, [focusHeading]);

  return (
    <main className={`room-layout${textSize.value === "large" ? " room-large-text" : ""}`}>
      <header className="room-heading">
        <div>
          <p className="round-label">{view.status === "completed" ? "Case complete" : view.currentRound.title}</p>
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
        <CaseBrief brief={view.brief} publicDilemma={view.publicDilemma}
          currentRound={view.currentRound} releasedEvidence={view.releasedEvidence} />
        <div className="room-pane boardroom-pane">
          <StakeholderCards stakeholders={view.stakeholders} />
          <BoardroomChat messages={view.chat} />
        </div>
        <ActionResults results={view.results} />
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
          <span className="muted">Decisions and rewind are coming in later milestones.</span>
          <button disabled>Rewind</button>
          <button className="primary-button" disabled>Make decision</button>
        </div>
      </footer>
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

  if (state.status === "ready") return <Room view={state.view} focusHeading={initialView !== null} />;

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
