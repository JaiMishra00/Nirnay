import { requestJson } from "./client";
import type { CasePreview } from "./cases";
import type { Candidate, Draft, DraftCommand, ProfessorFields } from "../types/studio";

export const getStakeholderTemplates = (signal: AbortSignal) =>
  requestJson<Record<string, string>>("/drafts/stakeholder-templates", { signal, cache: "no-store" });

const draftPath = (id: string) => `/drafts/${encodeURIComponent(id)}` as const;

export function createDraft(form: FormData) {
  return requestJson<Draft>("/drafts", { method: "POST", body: form });
}

export function getDraft(id: string, signal?: AbortSignal) {
  return requestJson<Draft>(draftPath(id), { cache: "no-store", signal });
}

function mutate<T>(path: `/${string}`, method: string, body: DraftCommand) {
  return requestJson<T>(path, {
    method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    signal: AbortSignal.timeout(130000),
  });
}

export function generateDraft(id: string, command: DraftCommand) {
  return mutate<Draft>(`${draftPath(id)}/generate`, "POST", command);
}

export function saveDraft(id: string, command: DraftCommand & ProfessorFields & { candidate: Candidate }) {
  return mutate<Draft>(draftPath(id), "PATCH", command);
}

export function publishDraft(id: string, command: DraftCommand) {
  return mutate<CasePreview>(`${draftPath(id)}/publish`, "POST", command);
}
