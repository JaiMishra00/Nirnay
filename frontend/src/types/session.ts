// Provisional student-facing payloads pending the B2.2 API handoff.
export interface Stakeholder {
  id: string;
  displayName: string;
  role: string;
  portrait?: string;
}

export interface ReleasedEvidence {
  id: string;
  title: string;
  text: string;
  source: { label: string; page?: number };
}

export interface StudentView {
  sessionId: string;
  caseVersionId: string;
  activeBranchId: string;
  revision: number;
  title: string;
  brief: string;
  publicDilemma: string;
  currentRound: { id: string; title: string; brief: string };
  stakeholders: Stakeholder[];
  releasedEvidence: ReleasedEvidence[];
  chat: { id: string; senderName: string; text: string }[];
  results: { id: string; optionLabel: string; explanation: string; effects: string[] }[];
  checkpoints: { id: string; roundId: string }[];
  status: "active" | "completed";
}

export interface SessionAccess {
  sessionId: string;
  accessSecret: string;
}

export interface StartedSession extends SessionAccess {
  view: StudentView;
}
