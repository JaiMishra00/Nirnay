import type { ChatMessage, SessionAccess, StudentView } from "../types/session";
import { requestJson } from "./client";

export interface SendMessageRequest {
  requestId: string;
  expectedRevision: number;
  text: string;
  stakeholderId: string | null;
  discuss?: boolean;
}

interface SendMessageResponse {
  messages: ChatMessage[];
  view: StudentView;
}

export function sendMessage(access: SessionAccess, message: SendMessageRequest, signal: AbortSignal) {
  return requestJson<SendMessageResponse>(`/sessions/${encodeURIComponent(access.sessionId)}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(message),
    signal,
  }, access.accessSecret);
}

export function getModelStatus(signal: AbortSignal) {
  return requestJson<{ mode: import("../types/session").ModelMode }>("/model-status", { signal, cache: "no-store" });
}
