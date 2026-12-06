import { useEffect, useState } from "react";
import { checkApiHealth } from "./api/client";
import { readSessionAccess } from "./api/sessions";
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
            Decision Room AI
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
          <span role="status">{healthLabels[health]}</span>
        </div>
      </header>
      {isStudio ? (
        <main className="page">
          <h1>Case Studio</h1>
          <p className="empty-state">Case authoring will be available here.</p>
        </main>
      ) : isRoom ? (
        <DecisionRoom initialView={initialView} />
      ) : (
        <CaseLibrary onStart={openRoom} />
      )}
    </>
  );
}
