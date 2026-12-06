import type { SessionAccess, StartedSession, StudentView } from "../types/session";
import { requestJson } from "./client";

const sessionKey = "decision-room.active-session";

export function startSession(caseVersionId: string) {
  return requestJson<StartedSession>("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caseVersionId }),
  });
}

export function getSession(access: SessionAccess, signal: AbortSignal) {
  return requestJson<StudentView>(
    `/sessions/${encodeURIComponent(access.sessionId)}`,
    { signal, cache: "no-store" },
    access.accessSecret,
  );
}

export function saveSessionAccess({ sessionId, accessSecret }: SessionAccess) {
  if (!sessionId || !accessSecret) throw new Error("Incomplete session credentials.");
  window.localStorage.setItem(sessionKey, JSON.stringify({ sessionId, accessSecret }));
}

export function readSessionAccess(): SessionAccess | null {
  try {
    const stored = window.localStorage.getItem(sessionKey);
    if (!stored) return null;
    const access: Partial<SessionAccess> | null = JSON.parse(stored);
    if (typeof access?.sessionId === "string" && access.sessionId &&
        typeof access.accessSecret === "string" && access.accessSecret) {
      return { sessionId: access.sessionId, accessSecret: access.accessSecret };
    }
  } catch {
    return null;
  }
  return null;
}
