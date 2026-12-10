from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import ValidationError

from app.cases.schemas import (
    BranchState, CaseVersion, Stakeholder, StakeholderReply, StudentMessage, StudentMessageEvent,
)
from app.models.schemas import (
    INSUFFICIENT_EVIDENCE, ModelAttempt, ModelError, ModelReply, ReplyModel, invalid_reply,
)
from app.retrieval.bm25 import rank_evidence
from app.retrieval.evidence import eligible_facts
from app.storage.chat_events import ChatEvent
from app.workflows.prompts import build_reply_input


@dataclass(frozen=True)
class ChatContext:
    case: CaseVersion
    branch_state: BranchState
    events: tuple[ChatEvent, ...]
    model: ReplyModel
    attempt: ModelAttempt


class ChatState(TypedDict, total=False):
    message: dict
    history: list[dict]
    speaker: dict
    evidence: list[dict]
    reply: dict
    candidate: dict


def load_context(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    return {"history": [
        {
            "speaker_id": event.payload.stakeholder_id if event.type == "stakeholder_reply" else None,
            "role": "student" if isinstance(event, StudentMessageEvent) else "stakeholder",
            "text": event.payload.text[:600],
        }
        for event in runtime.context.events[-24:]
    ]}


def select_speaker(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    case = runtime.context.case
    message = StudentMessage.model_validate(state["message"])
    speaker_id = message.stakeholder_id or case.default_stakeholder_id
    for speaker in case.stakeholders:
        if speaker.id == speaker_id:
            return {"speaker": speaker.model_dump(mode="json")}
    raise ModelError(422, "unknown_stakeholder", "Choose a stakeholder from this case.")


def retrieve_evidence(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    context = runtime.context
    speaker = Stakeholder.model_validate(state["speaker"])
    facts = eligible_facts(context.case, context.branch_state, speaker)
    return {"evidence": [
        document.metadata for document in rank_evidence(state["message"]["text"], facts)
    ]}


def generate_reply(state: ChatState, runtime: Runtime[ChatContext]) -> ChatState:
    evidence = state["evidence"]
    if not evidence:
        return {"reply": ModelReply(
            status="insufficient_evidence", reply=INSUFFICIENT_EVIDENCE, fact_ids=[], evidence_quotes=[]
        ).model_dump(mode="json")}

    speaker = Stakeholder.model_validate(state["speaker"])
    history = [
        {"role": turn["role"], "text": turn["text"]}
        for turn in state["history"] if turn["speaker_id"] in (None, speaker.id)
    ][-8:]
    input_ = build_reply_input(speaker, state["message"]["text"], history, evidence)
    try:
        reply = runtime.context.model.reply(input_, runtime.context.attempt)
        reply = ModelReply.model_validate(reply.model_dump() if isinstance(reply, ModelReply) else reply)
    except ValidationError:
        raise invalid_reply() from None
    return {"reply": reply.model_dump(mode="json")}


def validate_reply(state: ChatState) -> ChatState:
    supplied = {fact["id"]: " ".join(fact["text"].split()) for fact in state["evidence"]}
    reply = ModelReply.model_validate(state["reply"])
    for evidence in reply.evidence_quotes:
        quote = " ".join(evidence.quote.split())
        if evidence.fact_id not in supplied or quote not in supplied[evidence.fact_id]:
            raise invalid_reply()
    return {}


def return_candidate(state: ChatState) -> ChatState:
    reply = ModelReply.model_validate(state["reply"])
    text = INSUFFICIENT_EVIDENCE
    if reply.status == "grounded":
        titles = {fact["id"]: fact["title"] for fact in state["evidence"]}
        passages = "\n".join(f"{titles[item.fact_id]} — “{item.quote.strip()}”" for item in reply.evidence_quotes)
        text = f"{reply.reply}\n\nCase evidence\n{passages}"
    return {"candidate": StakeholderReply(
        stakeholder_id=state["speaker"]["id"],
        text=text,
        fact_ids=reply.fact_ids,
    ).model_dump(mode="json")}


_workflow = StateGraph(ChatState, context_schema=ChatContext)
_workflow.add_sequence([
    load_context, select_speaker, retrieve_evidence, generate_reply, validate_reply, return_candidate,
])
_workflow.add_edge(START, "load_context")
_workflow.add_edge("return_candidate", END)
chat_graph = _workflow.compile()
