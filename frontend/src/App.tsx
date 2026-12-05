import { useEffect, useState } from "react";
import { checkApiHealth } from "./api/client";

const healthLabels = {
  checking: "Checking API…",
  healthy: "API connected",
  unavailable: "API unavailable. Retrying…",
};

export default function App() {
  const [health, setHealth] = useState<keyof typeof healthLabels>("checking");
  const isStudio = window.location.pathname === "/studio";
  const title = isStudio ? "Case Studio" : "Case Library";
  const description = isStudio
    ? "Case authoring will be available here."
    : "Published cases will appear here.";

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
            <a href="/" aria-current={isStudio ? undefined : "page"}>
              Case Library
            </a>
            <a href="/studio" aria-current={isStudio ? "page" : undefined}>
              Case Studio
            </a>
          </nav>
          <span role="status">{healthLabels[health]}</span>
        </div>
      </header>
      <main className="page">
        <h1>{title}</h1>
        <p className="empty-state">{description}</p>
      </main>
    </>
  );
}
