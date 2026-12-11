import fixture from "../../../backend/fixtures/price_of_growth.json";
import type { ActionResult, ChatMessage, StudentView } from "../types/session";
import type { Candidate, Draft, Effect } from "../types/studio";

export const question = "Could a second shift cut the wait without compromising quality?";
export const publishedTitle = "The price of growth · Board review";
export const rationale = {
  expand: "Fund training and a dedicated inspection lead so extra assembly hours translate into inspected cars.",
  conserve: "Protect inspection quality while narrowing dealer allocations to shorten the wait.",
  market: "Tie dealer promises to inspected output so customers receive realistic delivery dates.",
};

const original: Candidate = {
  ...fixture,
  facts: fixture.facts.map((fact) => ({ requiresUnlock: false, ...fact })),
  rounds: fixture.rounds.map((round) => ({
    ...round,
    options: round.options.map((option) => ({
      ...option, rule: { ...option.rule, effects: option.rule.effects as Effect[] },
    })),
  })),
};
const card = (item: Candidate) => ({
  caseVersionId: item.id, title: item.title, brief: item.brief, publicDilemma: item.publicDilemma,
});
function released(item: Candidate, roundIndex: number, unlocked: Set<string>) {
  return item.facts.filter((fact) =>
    item.rounds.findIndex((entry) => entry.id === fact.availableFromRound) <= roundIndex &&
    (!fact.requiresUnlock || unlocked.has(fact.id)),
  ).map(({ id, title, text, source }) => ({
    id, title, text, source: { label: source.label, page: source.page ?? undefined },
  }));
}
const initial = (item: Candidate, branch = "opening"): StudentView => ({
  ...card(item), sessionId: "guided-room", activeBranchId: branch, revision: 0, currentRound: item.rounds[0],
  stakeholders: item.stakeholders.map(({ id, displayName, role }) => ({ id, displayName, role })),
  releasedEvidence: released(item, 0, new Set()),
  checkpoints: [{ id: item.rounds[0].id, roundId: item.rounds[0].id, roundTitle: item.rounds[0].title }],
  activity: [], results: [], chat: [], status: "active",
});
const pilot = original.facts.find((fact) => fact.id === "shift-pilot")!;
const citations = [{ factId: pilot.id, source: { label: pilot.source.label } }];
const conversation: ChatMessage[] = [
  { id: "question", senderName: "Student", text: question, citations: [] },
  { id: "operations", senderName: "Luca Moretti", stakeholderId: "operations", citations,
    text: "Yes, if we fund training and assign a dedicated inspection lead. The pilot puts capacity at 112 and the wait at 8 weeks. I’d verify that inspections can keep pace before promising dealers a shorter wait." },
  { id: "finance", senderName: "Maya Sen", stakeholderId: "finance", citations,
    replyToId: "operations", responseType: "challenge",
    text: "Before funding a permanent shift, I’d cap overtime spending and track the cost per extra car that passes inspection. Then we can decide whether to keep the shift." },
];
const variableNames: Record<string, string> = {
  capacityIndex: "Capacity index", waitlistWeeks: "Quoted wait (weeks)", allocationPolicy: "Allocation policy",
};

export function createTutorialTransport(): typeof fetch {
  let item = original;
  let view = initial(item);
  let variables = { ...item.initialState };
  let unlocked = new Set<string>();
  let rationales: string[] = [];
  let draft: Draft | undefined;
  let published: Candidate | undefined;

  function response(data: unknown, status = 200) {
    return Response.json(data, { status });
  }

  function activity(action: string) {
    return [...(view.activity ?? []), { timestamp: new Date().toISOString(), roundTitle: view.currentRound.title, action }];
  }

  return async (input, options) => {
    options?.signal?.throwIfAborted();
    const path = String(input).replace(/^\/api/, "");
    const method = options?.method ?? "GET";
    const body = typeof options?.body === "string" ? JSON.parse(options.body) : {};
    const candidates = published ? [original, published] : [original];
    if (path === "/model-status") return response({});
    if (path === "/cases") return response(candidates.map(card));
    if (path.startsWith("/cases/")) {
      const found = candidates.find((candidate) => candidate.id === path.slice(7));
      if (found) return response(card(found));
    }
    if (path === "/sessions" && method === "POST") {
      item = candidates.find((candidate) => candidate.id === body.caseVersionId) ?? original;
      view = initial(item);
      variables = { ...item.initialState };
      unlocked = new Set();
      rationales = [];
      return response({ sessionId: view.sessionId, accessSecret: "scripted", view }, 201);
    }
    if (path === "/sessions/guided-room") return response(view);
    if (path === "/sessions/guided-room/notes") return response({ text: "", revision: 0 });
    if (path === "/sessions/guided-room/messages" && view.chat.length === 0) {
      const messages = body.discuss ? conversation : conversation.slice(0, 2);
      view = { ...view, chat: messages, activity: activity("Discussed the second-shift pilot"), revision: view.revision + 1 };
      return response({ messages, view });
    }
    if (path === "/sessions/guided-room/interpret") {
      return response({ status: "mapped", optionId: "cap-to-verified-output", proposalId: "guided-proposal" });
    }
    if (path === "/sessions/guided-room/decisions" && view.status === "active") {
      const round = item.rounds.find((entry) => entry.id === view.currentRound.id)!;
      const option = round.options.find((entry) => entry.id === body.optionId);
      if (option) {
        const variableChanges: ActionResult["variableChanges"] = [];
        for (const effect of option.rule.effects) {
          if (effect.op === "unlock_fact") {
            unlocked.add(effect.factId);
          } else {
            const before = variables[effect.variable];
            const after = effect.op === "set" ? effect.value : Number(before) + effect.value;
            variables[effect.variable] = after;
            variableChanges.push({ variable: effect.variable, before, after });
          }
        }
        const outcome: ActionResult = {
          id: option.id, optionId: option.id, optionLabel: option.label, roundId: round.id,
          explanation: option.rule.fallbackExplanation, variableChanges,
          effects: variableChanges.map(({ variable, before, after }) => `${variableNames[variable]} ${before} → ${after}`),
        };
        const next = item.rounds[item.rounds.indexOf(round) + 1];
        rationales.push(body.rationale);
        view = {
          ...view, results: [...view.results, outcome], activity: activity(`Decided to ${option.label.toLowerCase()}`),
          revision: view.revision + 1, currentRound: next ?? round, status: next ? "active" : "completed",
          checkpoints: next ? [...view.checkpoints, { id: next.id, roundId: next.id, roundTitle: next.title }] : view.checkpoints,
          releasedEvidence: released(item, item.rounds.indexOf(next ?? round), unlocked),
        };
        return response({ outcome, view });
      }
    }
    if (path === "/sessions/guided-room/rewind" && body.checkpointId === item.rounds[0].id) {
      view = { ...initial(item, "alternate"), revision: view.revision + 1,
        activity: activity("Rewound to Production choice").map((entry, index, list) =>
          index < list.length - 1 ? { ...entry, active: false } : { ...entry, roundTitle: item.rounds[0].title }) };
      variables = { ...item.initialState };
      unlocked = new Set();
      rationales = [];
      return response(view);
    }
    if (path === "/sessions/guided-room/transcript" && view.status === "completed") {
      const lines = view.results.map((result, index) =>
        `## ${item.rounds[index].title}\n\n**Decision** — ${result.optionLabel}\n\n**Rationale** — ${rationales[index]}\n\n${result.explanation}\n\n${result.effects.map((effect) => "- " + effect).join("\n")}`);
      return new Response(`# ${item.title}\n\n${lines.join("\n\n")}\n`, { headers: { "Content-Type": "text/markdown" } });
    }
    if (path === "/drafts/stakeholder-templates") return response({});
    if (path === "/drafts" && options?.body instanceof FormData) {
      const form = options.body;
      draft = {
        id: "guided-draft", revision: 0, status: "intake", sourceVersionId: original.id, candidate: null,
        professorInputs: { dilemma: String(form.get("dilemma")), learningObjectives: String(form.get("learningObjectives")).split("\n"),
          teachingNotes: String(form.get("teachingNotes")), extractedPages: {} },
      };
      return response(draft, 201);
    }
    if (draft && path === "/drafts/guided-draft/generate") {
      draft = { ...draft, revision: 1, status: "review", candidate: { ...original } };
      return response(draft);
    }
    if (draft && path === "/drafts/guided-draft" && method === "PATCH") {
      draft = { ...draft, revision: 2, candidate: body.candidate };
      return response(draft);
    }
    if (draft?.candidate && path === "/drafts/guided-draft/publish") {
      published = { ...draft.candidate, id: "guided-board-review-v1", caseId: "guided-board-review" };
      return response(card(published));
    }
    return response({ detail: { code: "scripted_step", message: "Use the highlighted control to continue the demo." } }, 409);
  };
}
