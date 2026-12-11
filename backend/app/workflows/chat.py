import logging
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import ValidationError

from app.cases.schemas import BranchState, CaseVersion, Stakeholder, StakeholderReply, StudentMessage, StudentMessageEvent
from app.models.schemas import (
    INSUFFICIENT_EVIDENCE, InvalidModelReply, ModelAttempt, ModelError, ModelReply, ReplyModel, invalid_reply,
)
from app.retrieval.bm25 import rank_evidence, terms
from app.retrieval.evidence import eligible_facts
from app.storage.chat_events import ChatEvent
from app.workflows.prompts import build_reply_input


ROLE_QUESTIONS = {
    "finance": "Which costs or financial assumptions would you verify before committing?",
    "operations": "What would you verify about staffing, training, or quality before committing?",
    "brand": "What would you verify about customer expectations or brand risk before committing?",
    "strategy": "What trade-off does this evidence raise, and what would change your decision?",
}
DEFAULT_QUESTION = "What would you verify using this evidence before committing?"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatContext:
    case: CaseVersion
    branch_state: BranchState
    events: tuple[ChatEvent, ...]
    model: ReplyModel
    attempt: ModelAttempt
    model_mode: str = "fake"


class ChatState(TypedDict, total=False):
    message: dict
    discuss: bool
    speaker: dict
    candidate: dict
    follow_up: dict


def select_speaker(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    case = runtime.context.case
    message = StudentMessage.model_validate(state["message"])
    speaker_id = message.stakeholder_id or case.default_stakeholder_id
    for speaker in case.stakeholders:
        if speaker.id == speaker_id:
            return {"speaker": speaker.model_dump(mode="json")}
    raise ModelError(422, "unknown_stakeholder", "Choose a stakeholder from this case.")


def _contribution_context(reply: StakeholderReply, visible_ids: set[str]) -> dict:
    fact_ids = [fact_id for fact_id in reply.fact_ids if fact_id in visible_ids]
    if reply.evidence_fallback:
        return {"role": "case_evidence", "factIds": fact_ids}
    return {
        "role": "stakeholder",
        "speakerId": reply.stakeholder_id,
        "kind": reply.response_type or ("perspective" if reply.fact_ids else "insufficient_evidence"),
        "factIds": fact_ids,
    }


def _get_reply(
    context: ChatContext, speaker: Stakeholder, question: str, evidence: list[dict],
    previous: StakeholderReply | None = None,
) -> StakeholderReply:
    if not evidence:
        return StakeholderReply(stakeholder_id=speaker.id, text=INSUFFICIENT_EVIDENCE, fact_ids=[])

    by_id = {fact["id"]: fact for fact in evidence}
    visible_ids = set(by_id)
    current_events = [event for event in context.events[-8:] if event.round_id == context.branch_state.round_id]
    history = [
        {"role": "student", "text": event.payload.text[:600]} if isinstance(event, StudentMessageEvent)
        else _contribution_context(event.payload, visible_ids)
        for event in current_events
    ]
    target = _contribution_context(previous, visible_ids) if previous else None
    if target is not None and previous is not None:
        # The first speaker's fixed question gives the second speaker a point to address.
        target["question"] = previous.text.split("\n", 1)[0]
    input_ = build_reply_input(speaker, question, history, evidence, target)
    try:
        result = context.model.reply(input_, context.attempt)
        reply = ModelReply.model_validate(result.model_dump() if isinstance(result, ModelReply) else result)
    except ValidationError:
        raise invalid_reply("invalid_reply_schema") from None

    if reply.kind == "insufficient_evidence":
        return StakeholderReply(stakeholder_id=speaker.id, text=INSUFFICIENT_EVIDENCE, fact_ids=[])
    allowed_kinds = {"support", "challenge"} if previous else {"perspective"}
    if reply.kind not in allowed_kinds:
        raise invalid_reply("wrong_contribution_type")
    if not visible_ids.issuperset(reply.fact_ids):
        raise invalid_reply("citation_outside_supplied_evidence")
    follow_up = ROLE_QUESTIONS.get(speaker.role.casefold(), DEFAULT_QUESTION)
    passages = "\n\n".join(f"{by_id[fact_id]['title']}\n{by_id[fact_id]['text']}" for fact_id in reply.fact_ids)
    return StakeholderReply(
        stakeholder_id=speaker.id, text=f"{follow_up}\n\nCase evidence\n{passages}", fact_ids=reply.fact_ids,
        response_type=reply.kind if reply.kind in ("support", "challenge") else None,
    )


def generate_reply(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    context = runtime.context
    speaker = Stakeholder.model_validate(state["speaker"])
    question = state["message"]["text"]
    evidence = rank_evidence(question, eligible_facts(context.case, context.branch_state, speaker))
    exhibits = [document.metadata for document in evidence]
    try:
        primary = _get_reply(context, speaker, question, exhibits)
    except ModelError as error:
        if error.code != "invalid_model_reply":
            raise
        _log_invalid_reply(context, error, "first")
        fact = exhibits[0]
        primary = StakeholderReply(
            stakeholder_id=speaker.id, text=f"{fact['title']}\n\n{fact['text']}",
            fact_ids=[fact["id"]], evidence_fallback=True,
        )
    return {"candidate": primary.model_dump(mode="json")}


def _log_invalid_reply(context: ChatContext, error: ModelError, position: str) -> None:
    reason = error.reason if isinstance(error, InvalidModelReply) else "invalid_provider_output"
    logger.warning("Rejected stakeholder output mode=%s position=%s reason=%s", context.model_mode, position, reason)


def generate_second_reply(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    if not state.get("discuss"):
        return {}

    context = runtime.context
    first = StakeholderReply.model_validate(state["candidate"])
    if first.evidence_fallback:
        return {}
    if not first.fact_ids:
        first.discussion_outcome = "no_supported_response"
        return {"candidate": first.model_dump(mode="json")}

    question = state["message"]["text"]
    first_ids = set(first.fact_ids)
    best = None
    best_score = (0, False)
    for person in context.case.stakeholders:
        if person.id == first.stakeholder_id:
            continue
        facts = eligible_facts(context.case, context.branch_state, person)
        query = " ".join([question, *(fact.title for fact in facts if fact.id in first_ids)])
        documents = rank_evidence(query, facts)
        if not documents:
            continue
        query_terms = set(terms(query))
        score = (
            max(len(query_terms.intersection(terms(doc.page_content))) for doc in documents),
            any(doc.metadata["id"] not in first_ids for doc in documents),
        )
        if score > best_score:
            best = person, [doc.metadata for doc in documents]
            best_score = score

    if best is None:
        first.discussion_outcome = "no_eligible_stakeholder"
    else:
        person, evidence = best
        try:
            second = _get_reply(context, person, question, evidence, first)
        except ModelError as error:
            if error.code == "invalid_model_reply":
                _log_invalid_reply(context, error, "second")
            first.discussion_outcome = "unavailable"
        else:
            if second.fact_ids:
                return {"follow_up": second.model_dump(mode="json")}
            first.discussion_outcome = "no_supported_response"
    return {"candidate": first.model_dump(mode="json")}


_workflow = StateGraph(ChatState, context_schema=ChatContext)
_workflow.add_sequence([select_speaker, generate_reply, generate_second_reply])
_workflow.add_edge(START, "select_speaker")
_workflow.add_edge("generate_second_reply", END)
chat_graph = _workflow.compile()
