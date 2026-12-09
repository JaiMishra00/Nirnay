import type { ActionResult, SessionAccess, StudentView } from "../types/session";
import { requestJson } from "./client";

interface DecisionCommand {
  requestId: string;
  expectedRevision: number;
}

export interface InterpretStrategyRequest extends DecisionCommand {
  strategy: string;
}

export interface SubmitDecisionRequest extends DecisionCommand {
  roundId: string;
  optionId: string;
  rationale: string;
  proposalId?: string;
}

export type StrategyMapping =
  | { status: "mapped"; optionId: string; proposalId: string }
  | { status: "ambiguous" | "unsupported" };

export function interpretStrategy(access: SessionAccess, strategy: InterpretStrategyRequest, signal: AbortSignal) {
  return requestJson<StrategyMapping>(`/sessions/${encodeURIComponent(access.sessionId)}/interpret`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(strategy),
    signal,
  }, access.accessSecret);
}

export function submitDecision(access: SessionAccess, decision: SubmitDecisionRequest, signal: AbortSignal) {
  return requestJson<{ outcome: ActionResult; view: StudentView }>(
    `/sessions/${encodeURIComponent(access.sessionId)}/decisions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(decision),
      signal,
    }, access.accessSecret,
  );
}
