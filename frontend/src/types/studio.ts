type Scalar = string | number | boolean;
export type Effect = { op: "set"; variable: string; value: Scalar }
  | { op: "increment"; variable: string; value: number }
  | { op: "unlock_fact"; factId: string };

export interface DraftFact {
  id: string; title: string; text: string; keywords: string[];
  source: { label: string; page?: number | null };
  availableFromRound: string; requiresUnlock: boolean;
}
export interface DraftStakeholder {
  id: string; displayName: string; role: string; persona: string; archetype?: string | null; evidenceIds: string[]; portrait?: string | null;
}
export interface DraftOption {
  id: string; label: string; description: string;
  rule: { id: string; fallbackExplanation: string; effects: Effect[] };
}
export interface DraftRound {
  id: string; title: string; brief: string; options: DraftOption[];
}
export interface Candidate {
  id: string; caseId: string; version: number; schemaVersion: number; title: string; brief: string;
  publicDilemma: string; defaultStakeholderId: string; initialState: Record<string, Scalar>;
  facts: DraftFact[]; stakeholders: DraftStakeholder[]; rounds: DraftRound[];
}
export interface ProfessorFields {
  teachingNotes: string; learningObjectives: string[]; dilemma: string;
}
export interface Draft {
  id: string; revision: number; status: "intake" | "review" | "published";
  sourceVersionId: string | null;
  professorInputs: ProfessorFields & { extractedPages: Record<string, string> };
  candidate: Candidate | null;
}
export interface DraftCommand {
  requestId: string; expectedRevision: number;
}
