import { requestJson } from "./client";

export type Role = "student" | "professor";
export interface Account { id: string; username: string; role: Role; classCode?: string | null }
export interface SavedSimulation {
  sessionId: string;
  caseVersionId: string;
  title: string;
  roundTitle: string;
  status: "active" | "completed";
  decisions: number;
  rounds: number;
}
export interface ClassSimulation extends SavedSimulation {
  assignmentId?: string | null;
  rewinds: number;
  activity: { timestamp: string; roundTitle: string; action: string; active: boolean; option?: string | null }[];
}
export interface ClassStudent { username: string; simulations: ClassSimulation[] }

export const getAccount = (signal?: AbortSignal) => requestJson<Account | null>("/account", { signal, cache: "no-store" });
export const getSavedSimulations = (signal: AbortSignal) =>
  requestJson<SavedSimulation[]>("/account/simulations", { signal, cache: "no-store" });
export const getClassProgress = (signal: AbortSignal) =>
  requestJson<ClassStudent[]>("/account/class", { signal, cache: "no-store" });
export const signOut = () => requestJson<void>("/account/logout", { method: "POST" });

export function authenticate(username: string, password: string, role: Role, registration?: { classCode: string }) {
  return requestJson<Account>(registration ? "/account/register" : "/account/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, role, ...registration }),
  });
}

export interface ClassAssignment {
  id: string;
  caseVersionId: string;
  title: string;
  sessionId?: string;
  status?: "active" | "completed";
  enrolled?: number;
  started?: number;
  completed?: number;
}

export const getAssignments = (signal: AbortSignal) =>
  requestJson<ClassAssignment[]>("/account/assignments", { signal, cache: "no-store" });

export const assignCase = (caseVersionId: string) =>
  requestJson<ClassAssignment>("/account/assignments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caseVersionId }),
  });
