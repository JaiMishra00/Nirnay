from typing import Literal

from pydantic import Field

from app.cases.schemas import BranchState, CaseVersion, Fact, Record, Source
from app.simulation.sessions import SessionContext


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


class ChatMessage(Record):
    id: str
    sender_name: str
    text: str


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


def released_facts(case: CaseVersion, state: BranchState) -> list[Fact]:
    round_positions = {round_.id: index for index, round_ in enumerate(case.rounds)}
    current_position = round_positions[state.round_id]
    unlocked = set(state.unlocked_fact_ids)
    return [
        fact
        for fact in case.facts
        if round_positions[fact.available_from_round] <= current_position
        and (not fact.requires_unlock or fact.id in unlocked)
    ]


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
        checkpoints=[
            CheckpointSummary(id=checkpoint.id, round_id=checkpoint.round_id)
            for checkpoint in context.checkpoints
        ],
        status=state.status,
    )
