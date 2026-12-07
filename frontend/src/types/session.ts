export interface Stakeholder {
  id: string;
  displayName: string;
  role: string;
  portrait?: string;
}

export interface EvidenceSource {
  label: string;
  page?: number;
}

export interface ReleasedEvidence {
  id: string;
  title: string;
  text: string;
  source: EvidenceSource;
}

export interface ChatCitation {
  factId: string;
  source: EvidenceSource;
}

export interface ChatMessage {
  id: string;
  senderName: string;
  text: string;
  stakeholderId?: string;
  citations: ChatCitation[];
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
  chat: ChatMessage[];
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
