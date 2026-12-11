import type { SessionAccess } from "../types/session";
import { request } from "./client";

export async function downloadTranscript(access: SessionAccess, signal: AbortSignal) {
  const response = await request(`/api/sessions/${encodeURIComponent(access.sessionId)}/transcript`, {
    headers: { Accept: "text/markdown", ...(access.accessSecret ? { Authorization: `Bearer ${access.accessSecret}` } : {}) },
    cache: "no-store",
    signal,
  });
  if (response.status === 401) throw new Error("This session is no longer accessible.");
  if (response.status === 409) throw new Error("Complete the case before downloading a transcript.");
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("text/markdown")) {
    throw new Error("Could not download the transcript. Try again.");
  }
  return response.blob();
}
