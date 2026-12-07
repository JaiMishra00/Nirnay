from typing import Literal

from pydantic import Field

from app.cases.schemas import CaseVersion, Record, Source, StudentMessageEvent
from app.retrieval.evidence import released_facts
from app.simulation.sessions import SessionContext
from app.storage.chat_events import ChatEvent


class CaseCard(Record):
    case_version_id: str
    title: str
    brief: str


class CasePreview(CaseCard):
    public_dilemma: str


class PublicRound(Record):
    id: str
    title: str
    brief: str


class PublicStakeholder(Record):
    id: str
    display_name: str
    role: str
    portrait: str | None = None


class ReleasedEvidence(Record):
    id: str
    title: str
    text: str
    source: Source


class Citation(Record):
    fact_id: str
    source: Source


class ChatMessage(Record):
    id: str
    sender_name: str
    text: str
    stakeholder_id: str | None = None
    citations: list[Citation] = Field(default_factory=list)


class ActionResult(Record):
    id: str
    option_label: str
    explanation: str
    effects: list[str]


class CheckpointSummary(Record):
    id: str
    round_id: str


class StudentView(CasePreview):
    session_id: str
    active_branch_id: str
    revision: int
    current_round: PublicRound
    stakeholders: list[PublicStakeholder]
    released_evidence: list[ReleasedEvidence]
    chat: list[ChatMessage] = Field(default_factory=list)
    results: list[ActionResult] = Field(default_factory=list)
    checkpoints: list[CheckpointSummary] = Field(default_factory=list)
    status: Literal["active", "completed"]


def case_card(case: CaseVersion) -> CaseCard:
    return CaseCard(case_version_id=case.id, title=case.title, brief=case.brief)


def case_preview(case: CaseVersion) -> CasePreview:
    return CasePreview(**case_card(case).model_dump(), public_dilemma=case.public_dilemma)


def chat_message(case: CaseVersion, event: ChatEvent) -> ChatMessage:
    if isinstance(event, StudentMessageEvent):
        return ChatMessage(id=event.id, sender_name="Student", text=event.payload.text)

    reply = event.payload
    speaker = next(stakeholder for stakeholder in case.stakeholders if stakeholder.id == reply.stakeholder_id)
    sources = {fact.id: fact.source for fact in case.facts}
    return ChatMessage(
        id=event.id, sender_name=speaker.display_name, text=reply.text, stakeholder_id=speaker.id,
        citations=[Citation(fact_id=fact_id, source=sources[fact_id]) for fact_id in reply.fact_ids],
    )


def student_view(context: SessionContext) -> StudentView:
    case = context.case
    state = context.branch.state
    current_round = next(round_ for round_ in case.rounds if round_.id == state.round_id)
    return StudentView(
        **case_preview(case).model_dump(),
        session_id=context.session.id,
        active_branch_id=context.branch.id,
        revision=context.session.revision,
        current_round=PublicRound(id=current_round.id, title=current_round.title, brief=current_round.brief),
        stakeholders=[
            PublicStakeholder(
                id=stakeholder.id,
                display_name=stakeholder.display_name,
                role=stakeholder.role,
                portrait=stakeholder.portrait,
            )
            for stakeholder in case.stakeholders
        ],
        released_evidence=[
            ReleasedEvidence(id=fact.id, title=fact.title, text=fact.text, source=fact.source)
            for fact in released_facts(case, state)
        ],
        chat=[chat_message(case, event) for event in context.chat_events],
        checkpoints=[
            CheckpointSummary(id=checkpoint.id, round_id=checkpoint.round_id)
            for checkpoint in context.checkpoints
        ],
        status=state.status,
    )
