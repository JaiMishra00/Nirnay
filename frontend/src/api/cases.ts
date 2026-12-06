import { requestJson } from "./client";

// Provisional public payloads pending the B2.2 API handoff.
export interface CaseCard {
  caseVersionId: string;
  title: string;
  brief: string;
}

export interface CasePreview extends CaseCard {
  publicDilemma: string;
}

export function listCases(signal: AbortSignal) {
  return requestJson<CaseCard[]>("/cases", { signal, cache: "no-store" });
}

export function getCasePreview(caseVersionId: string, signal: AbortSignal) {
  return requestJson<CasePreview>(`/cases/${encodeURIComponent(caseVersionId)}`, {
    signal,
    cache: "no-store",
  });
}
