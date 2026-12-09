import type { SessionAccess, StudentView } from "../types/session";
import { requestJson } from "./client";

export interface RewindCommand {
  requestId: string;
  expectedRevision: number;
  checkpointId: string;
}

export function rewindSession(access: SessionAccess, command: RewindCommand) {
  return requestJson<StudentView>(`/sessions/${encodeURIComponent(access.sessionId)}/rewind`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(command),
    signal: AbortSignal.timeout(10000),
  }, access.accessSecret);
}
