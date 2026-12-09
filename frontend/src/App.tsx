import { useEffect, useState } from "react";
import { checkApiHealth } from "./api/client";
import { readSessionAccess } from "./api/sessions";
import CaseStudio from "./pages/CaseStudio";
import CaseLibrary from "./pages/CaseLibrary";
import DecisionRoom from "./pages/DecisionRoom";
import type { StudentView } from "./types/session";

const healthLabels = {
  checking: "Checking API…",
  healthy: "API connected",
  unavailable: "API unavailable. Retrying…",
};

export default function App() {
  const [health, setHealth] = useState<keyof typeof healthLabels>("checking");
  const [path, setPath] = useState(window.location.pathname);
  const [initialView, setInitialView] = useState<StudentView | null>(null);
  const isStudio = path === "/studio";
  const isRoom = path === "/room";

  useEffect(() => {
    function updatePath() {
      setInitialView(null);
      setPath(window.location.pathname);
    }
    window.addEventListener("popstate", updatePath);
    return () => window.removeEventListener("popstate", updatePath);
  }, []);

  function openRoom(view: StudentView) {
    window.history.pushState(null, "", "/room");
    setInitialView(view);
    setPath("/room");
  }

  useEffect(() => {
    const controller = new AbortController();
    let nextCheck: number | undefined;

    async function refreshHealth() {
      try {
        const signal = AbortSignal.any([
          controller.signal,
          AbortSignal.timeout(3000),
        ]);
        await checkApiHealth(signal);
        if (!controller.signal.aborted) setHealth("healthy");
      } catch {
        if (!controller.signal.aborted) setHealth("unavailable");
      } finally {
        if (!controller.signal.aborted) {
          nextCheck = window.setTimeout(refreshHealth, 5000);
        }
      }
    }

    void refreshHealth();
    return () => {
      controller.abort();
      window.clearTimeout(nextCheck);
    };
  }, []);

  return (
    <>
      <header className="site-header">
        <div className="site-header-inner">
          <a className="brand" href="/">
            <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="4" width="18" height="16" rx="2" /><path d="m7 8 4 4-4 4m6 0h4" />
            </svg>
            Nirnay
          </a>
          <nav className="site-nav" aria-label="Main navigation">
            <a href="/" aria-current={!isStudio && !isRoom ? "page" : undefined}>
              Case Library
            </a>
            <a href="/studio" aria-current={isStudio ? "page" : undefined}>
              Case Studio
            </a>
            {!isRoom && readSessionAccess() && <a href="/room">Resume session</a>}
          </nav>
          <span className="health-status" data-state={health} role="status">{healthLabels[health]}</span>
        </div>
      </header>
      {isStudio ? (
        <CaseStudio onStart={openRoom} />
      ) : isRoom ? (
        <DecisionRoom initialView={initialView} />
      ) : (
        <CaseLibrary onStart={openRoom} />
      )}
    </>
  );
}
