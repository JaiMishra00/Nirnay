export type ModelMode = "fake" | "openai" | "gemini" | "anthropic" | "cline" | "ollama";

export interface Stakeholder {
  id: string;
  displayName: string;
  role: string;
  archetype?: string;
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
  responseType?: "support" | "challenge";
  replyToId?: string;
  evidenceFallback?: true;
  discussionOutcome?: "no_eligible_stakeholder" | "no_supported_response" | "unavailable";
}

export interface DecisionOption {
  id: string;
  label: string;
  description: string;
}

type StateValue = string | number | boolean;

export interface ActionResult {
  id: string;
  optionId: string;
  optionLabel: string;
  roundId: string;
  explanation: string;
  effects: string[];
  variableChanges: { variable: string; before: StateValue; after: StateValue }[];
}

export interface StudentView {
  sessionId: string;
  caseVersionId: string;
  activeBranchId: string;
  revision: number;
  title: string;
  brief: string;
  publicDilemma: string;
  currentRound: { id: string; title: string; brief: string; options: DecisionOption[] };
  stakeholders: Stakeholder[];
  releasedEvidence: ReleasedEvidence[];
  chat: ChatMessage[];
  results: ActionResult[];
  checkpoints: { id: string; roundId: string; roundTitle?: string }[];
  activity?: { timestamp: string; roundTitle: string; action: string; active?: boolean }[];
  status: "active" | "completed";
}

export interface SessionAccess {
  sessionId: string;
  accessSecret?: string;
}

export interface StartedSession extends SessionAccess {
  view: StudentView;
}
