import { useEffect, useState } from "react";
import { checkApiHealth } from "./api/client";
import { getAccount, signOut, type Account } from "./api/accounts";
import { readSessionAccess, roomUrl } from "./api/sessions";
import AccountPanel from "./components/AccountPanel";
import CaseStudio from "./pages/CaseStudio";
import CaseLibrary from "./pages/CaseLibrary";
import DecisionRoom from "./pages/DecisionRoom";
import Classroom from "./pages/Classroom";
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
  const [account, setAccount] = useState<Account | null>();
  const [showAccount, setShowAccount] = useState(false);
  const [accountError, setAccountError] = useState("");
  const isStudio = path === "/studio";
  const isRoom = path === "/room";
  const isClassroom = path === "/classroom";

  useEffect(() => {
    const controller = new AbortController();
    void getAccount(controller.signal).then(
      (profile) => { if (!controller.signal.aborted) setAccount(profile); },
      () => { if (!controller.signal.aborted) setAccount(null); },
    );
    return () => controller.abort();
  }, []);

  useEffect(() => {
    function updatePath() {
      setInitialView(null);
      setPath(window.location.pathname);
    }
    window.addEventListener("popstate", updatePath);
    return () => window.removeEventListener("popstate", updatePath);
  }, []);

  function openRoom(view: StudentView) {
    window.history.pushState(null, "", roomUrl(view.sessionId));
    setInitialView(view);
    setPath("/room");
  }

  async function logOut() {
    try {
      await signOut();
      window.location.assign("/");
    } catch {
      setAccountError("Could not sign out. Try again.");
    }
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
            <a href="/" aria-current={!isStudio && !isRoom && !isClassroom ? "page" : undefined}>
              Case Library
            </a>
            <a href="/studio" aria-current={isStudio ? "page" : undefined}>Case Studio</a>
            {account?.role === "professor" &&
              <a href="/classroom" aria-current={isClassroom ? "page" : undefined}>My class</a>}
            {!account && !isRoom && readSessionAccess() && <a href="/room">Resume guest session</a>}
          </nav>
          {account ? <div className="button-row account-nav"><span>{account.username} · {account.role}</span>
            <button onClick={() => void logOut()}>Sign out</button></div> : account === null &&
            <button onClick={() => setShowAccount(!showAccount)} aria-expanded={showAccount}>Sign in</button>}
          <span className="health-status" data-state={health} role="status">{healthLabels[health]}</span>
        </div>
      </header>
      {accountError && <p className="page" role="alert">{accountError}</p>}
      {showAccount && account === null && <AccountPanel onSignIn={(profile) => {
        setAccount(profile);
        setShowAccount(false);
      }} />}
      {account === undefined ? <main className="page"><p role="status">Checking account…</p></main> : isStudio ? (
        account?.role === "professor" ? <CaseStudio onStart={openRoom} /> :
          <main className="page"><h1>Case Studio</h1><p>Sign in as a professor to author and publish cases.</p>
            {account === null && <button onClick={() => setShowAccount(true)}>Professor sign-in</button>}
          </main>
      ) : isClassroom ? (
        account?.role === "professor" ? <Classroom account={account} /> :
          <main className="page"><h1>Class progress</h1><p>Sign in as a professor to see your class.</p></main>
      ) : isRoom ? (
        <DecisionRoom initialView={initialView} />
      ) : (
        <CaseLibrary key={account?.id ?? "guest"} account={account} onStart={openRoom} />
      )}
    </>
  );
}
