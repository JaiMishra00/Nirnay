import type { SessionAccess, StartedSession, StudentView } from "../types/session";
import { isScripted, requestJson } from "./client";

const sessionKey = "decision-room.active-session";
const savedPrefix = "decision-room.saved-session.";
let scriptedAccess: SessionAccess | null = null;

export const roomUrl = (sessionId: string) => `/room?session=${encodeURIComponent(sessionId)}`;

export function startSession(caseVersionId: string, assignmentId?: string) {
  return requestJson<StartedSession>("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caseVersionId, assignmentId }),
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
  if (isScripted()) {
    scriptedAccess = { sessionId, accessSecret };
    return;
  }
  const serialized = JSON.stringify({ sessionId, accessSecret });
  window.localStorage.setItem(`${savedPrefix}${sessionId}`, serialized);
  window.localStorage.setItem(sessionKey, serialized);
}

function readStoredAccess(key: string): SessionAccess | null {
  try {
    const stored = window.localStorage.getItem(key);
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

export function readSessionAccess(): SessionAccess | null {
  if (isScripted()) return scriptedAccess;
  const sessionId = new URLSearchParams(window.location.search).get("session");
  if (!sessionId) return readStoredAccess(sessionKey);
  const legacy = readStoredAccess(sessionKey);
  return readStoredAccess(`${savedPrefix}${sessionId}`) ?? (legacy?.sessionId === sessionId ? legacy : { sessionId });
}

export function guestSessions(): SessionAccess[] {
  if (isScripted()) return [];
  const latest = readStoredAccess(sessionKey);
  const entries = new Map<string, SessionAccess>();
  if (latest) entries.set(latest.sessionId, latest);
  try {
    for (const key of Object.keys(window.localStorage)) {
      if (!key.startsWith(savedPrefix)) continue;
      const access = readStoredAccess(key);
      if (access) entries.set(access.sessionId, access);
    }
  } catch { /* Browser storage may be disabled. */ }
  return [...entries.values()];
}

export async function claimGuestSession(access: SessionAccess) {
  const oldNotesKey = "decision-room.notes." + access.sessionId;
  let oldNotes: string | null = null;
  try { oldNotes = window.localStorage.getItem(oldNotesKey); }
  catch { /* Ownership can still be saved on the server. */ }
  if (oldNotes) {
    const current = await getNotes(access, AbortSignal.timeout(10000));
    if (current.revision === 0) await saveNotes(access, { text: oldNotes, revision: 0 });
  }
  await requestJson<void>(`/sessions/${encodeURIComponent(access.sessionId)}/claim`, { method: "POST" }, access.accessSecret);
  try {
    window.localStorage.removeItem(oldNotesKey);
    window.localStorage.removeItem(`${savedPrefix}${access.sessionId}`);
    if (readStoredAccess(sessionKey)?.sessionId === access.sessionId) window.localStorage.removeItem(sessionKey);
  } catch { /* The server has already saved ownership. */ }
}

export interface SessionNotes { text: string; revision: number }

export function getNotes(access: SessionAccess, signal: AbortSignal) {
  return requestJson<SessionNotes>(`/sessions/${encodeURIComponent(access.sessionId)}/notes`,
    { signal, cache: "no-store" }, access.accessSecret);
}

export function saveNotes(access: SessionAccess, notes: SessionNotes) {
  return requestJson<SessionNotes>(`/sessions/${encodeURIComponent(access.sessionId)}/notes`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(notes), keepalive: true,
  }, access.accessSecret);
}
