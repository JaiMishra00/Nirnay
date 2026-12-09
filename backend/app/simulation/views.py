from typing import Literal

from pydantic import Field

from app.cases.schemas import CaseVersion, DecisionCommittedEvent, Record, Source, StudentMessageEvent, VariableChange
from app.retrieval.evidence import released_facts
from app.simulation.sessions import SessionContext
from app.storage.chat_events import ChatEvent


class CaseCard(Record):
    case_version_id: str
    title: str
    brief: str


class CasePreview(CaseCard):
    public_dilemma: str


class PublicOption(Record):
    id: str
    label: str
    description: str


class PublicRound(Record):
    id: str
    title: str
    brief: str
    options: list[PublicOption]


class PublicStakeholder(Record):
    id: str
    display_name: str
    role: str
    archetype: str | None = None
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
    option_id: str
    option_label: str
    round_id: str
    explanation: str
    effects: list[str]
    variable_changes: list[VariableChange]


class CheckpointSummary(Record):
    id: str
    round_id: str
    round_title: str | None = None


class ActivityEntry(Record):
    timestamp: str
    round_title: str
    action: str


CURATED_ARCHETYPES = {
    "finance": "Cautious CFO",
    "operations": "Capacity builder focused on quality",
    "brand": "Defender of scarcity and craftsmanship",
    "strategy": "Adviser who weighs trade-offs",
}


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
    activity: list[ActivityEntry] = Field(default_factory=list)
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


def action_result(case: CaseVersion, event: DecisionCommittedEvent) -> ActionResult:
    decision = event.payload
    round_ = next(item for item in case.rounds if item.id == event.round_id)
    option = next(item for item in round_.options if item.id == decision.option_id)
    return ActionResult(
        id=event.id, option_id=option.id, option_label=option.label, round_id=round_.id,
        explanation=decision.explanation, variable_changes=decision.variable_changes,
        effects=[_display_change(case, change) for change in decision.variable_changes],
    )


def _display_change(case: CaseVersion, change: VariableChange) -> str:
    before, after = change.before, change.after
    if case.case_id == "price-of-growth" and type(before) is int and type(after) is int:
        delta = f"{after - before:+d}".replace("-", "−")
        if change.variable == "capacityIndex":
            # The curated capacity index expresses output against its 100-point baseline.
            return f"Capacity {delta}%"
        if change.variable == "waitlistWeeks":
            return f"Waitlist {delta} weeks"
    return f"{change.variable}: {before} → {after}"


def student_view(context: SessionContext) -> StudentView:
    case = context.case
    state = context.branch.state
    current_round = next(round_ for round_ in case.rounds if round_.id == state.round_id)
    round_titles = {round_.id: round_.title for round_ in case.rounds}
    option_labels = {(round_.id, option.id): option.label for round_ in case.rounds for option in round_.options}
    names = {person.id: person.display_name for person in case.stakeholders}
    activity = [ActivityEntry(timestamp=event.timestamp, round_title=round_titles[event.round_id],
                              action="Question sent" if isinstance(event, StudentMessageEvent)
                              else f"{names[event.payload.stakeholder_id]} replied") for event in context.chat_events]
    activity.extend(ActivityEntry(timestamp=event.timestamp, round_title=round_titles[event.round_id],
                                  action=f"Decision committed · {option_labels[(event.round_id, event.payload.option_id)]}")
                    for event in context.decision_events)
    decisions_by_cursor = {(event.branch_id, event.sequence): event for event in context.decision_events}
    for checkpoint in context.checkpoints:
        decision = decisions_by_cursor.get((checkpoint.branch_id, checkpoint.event_cursor - 1))
        if decision:
            activity.append(ActivityEntry(timestamp=decision.timestamp, round_title=round_titles[checkpoint.round_id],
                                          action="Round opened"))
    activity.extend(ActivityEntry(timestamp=timestamp, round_title=round_titles[round_id], action="Rewound to round opening")
                    for timestamp, round_id in context.rewinds)
    return StudentView(
        **case_preview(case).model_dump(),
        session_id=context.session.id,
        active_branch_id=context.branch.id,
        revision=context.session.revision,
        current_round=PublicRound(
            id=current_round.id, title=current_round.title, brief=current_round.brief,
            options=[
                PublicOption(id=option.id, label=option.label, description=option.description)
                for option in current_round.options
            ] if state.status == "active" else [],
        ),
        stakeholders=[
            PublicStakeholder(
                id=stakeholder.id,
                display_name=stakeholder.display_name,
                role=stakeholder.role,
                archetype=stakeholder.archetype or (CURATED_ARCHETYPES.get(stakeholder.id) if case.case_id == "price-of-growth" else None),
                portrait=stakeholder.portrait,
            )
            for stakeholder in case.stakeholders
        ],
        released_evidence=[
            ReleasedEvidence(id=fact.id, title=fact.title, text=fact.text, source=fact.source)
            for fact in released_facts(case, state)
        ],
        chat=[chat_message(case, event) for event in context.chat_events],
        results=[action_result(case, event) for event in context.decision_events],
        checkpoints=[
            CheckpointSummary(
                id=checkpoint.id, round_id=checkpoint.round_id, round_title=round_titles[checkpoint.round_id],
            )
            for checkpoint in context.checkpoints
        ],
        activity=sorted(activity, key=lambda item: item.timestamp),
        status=state.status,
    )
