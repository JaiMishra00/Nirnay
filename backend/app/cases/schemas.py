from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    JsonValue,
    StringConstraints,
    model_validator,
)
from pydantic.alias_generators import to_camel

from app.cases.archetypes import STAKEHOLDER_TEMPLATES


Text = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
Id = Annotated[str, StringConstraints(min_length=1, pattern=r"^\S+$")]
PositiveInt = Annotated[int, Field(gt=0)]
NonnegativeInt = Annotated[int, Field(ge=0)]
Number = int | FiniteFloat
Scalar = bool | Number | str


class Record(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        extra="forbid",
        strict=True,
    )


class Source(Record):
    label: Text
    page: PositiveInt | None = None


ProfileText = Annotated[str, StringConstraints(max_length=320)]


class StakeholderBehavior(Record):
    objectives: ProfileText = ""
    starting_stance: ProfileText = ""
    risk_appetite: ProfileText = ""
    assertiveness: ProfileText = ""
    openness_to_persuasion: ProfileText = ""
    red_lines: ProfileText = ""
    change_mind_if: ProfileText = ""
    relationships: ProfileText = ""
    decision_authority: ProfileText = ""
    information_reveal: ProfileText = ""


class Stakeholder(Record):
    id: Id
    display_name: Text
    role: Text
    persona: Text
    archetype: Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")] | None = None
    evidence_ids: list[Id]
    portrait: Text | None = None
    templates: Annotated[list[Text], Field(max_length=10)] = Field(default_factory=list)
    behavior: StakeholderBehavior | None = None

    @model_validator(mode="after")
    def validate_templates(self) -> Self:
        selected = set(self.templates)
        if len(selected) != len(self.templates) or not selected <= STAKEHOLDER_TEMPLATES.keys():
            raise ValueError("Choose distinct templates from the stakeholder catalog")
        return self


class Fact(Record):
    id: Id
    title: Text
    text: Text
    keywords: list[Text]
    source: Source
    available_from_round: Id
    requires_unlock: bool = False


class SetEffect(Record):
    op: Literal["set"]
    variable: Id
    value: Scalar


class IncrementEffect(Record):
    op: Literal["increment"]
    variable: Id
    value: Number


class UnlockFactEffect(Record):
    op: Literal["unlock_fact"]
    fact_id: Id


Effect = Annotated[SetEffect | IncrementEffect | UnlockFactEffect, Field(discriminator="op")]


class Rule(Record):
    id: Id
    effects: Annotated[list[Effect], Field(min_length=1)]
    fallback_explanation: Text


class Option(Record):
    id: Id
    label: Text
    description: Text
    rule: Rule


class Round(Record):
    id: Id
    title: Text
    brief: Text
    options: Annotated[list[Option], Field(min_length=1)]


def _unique_ids(ids: list[str], kind: str) -> set[str]:
    unique = set(ids)
    if len(unique) != len(ids):
        raise ValueError(f"duplicate {kind} IDs")
    return unique


def _scalar_kind(value: Scalar) -> type:
    # bool is an int subclass in Python, so compare concrete types here.
    kind = type(value)
    return int if kind is float else kind


class CaseVersion(Record):
    id: Id
    case_id: Id
    version: PositiveInt
    schema_version: Annotated[int, Field(ge=1, le=1)]
    title: Text
    brief: Text
    public_dilemma: Text
    stakeholders: Annotated[list[Stakeholder], Field(min_length=1)]
    default_stakeholder_id: Id
    facts: list[Fact]
    initial_state: dict[Id, Scalar]
    rounds: Annotated[list[Round], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        stakeholder_ids = _unique_ids([item.id for item in self.stakeholders], "stakeholder")
        fact_ids = _unique_ids([item.id for item in self.facts], "fact")
        round_ids = _unique_ids([item.id for item in self.rounds], "round")
        options = [option for round_ in self.rounds for option in round_.options]
        _unique_ids([option.id for option in options], "option")
        _unique_ids([option.rule.id for option in options], "rule")

        if self.default_stakeholder_id not in stakeholder_ids:
            raise ValueError("defaultStakeholderId must refer to a stakeholder")
        for stakeholder in self.stakeholders:
            _unique_ids(stakeholder.evidence_ids, "stakeholder evidence")
            if not set(stakeholder.evidence_ids) <= fact_ids:
                raise ValueError("stakeholder evidenceIds must refer to facts")
        for fact in self.facts:
            if fact.available_from_round not in round_ids:
                raise ValueError("availableFromRound must refer to a round")
        for option in options:
            self._validate_rule(option.rule, fact_ids)
        return self

    def _validate_rule(self, rule: Rule, fact_ids: set[str]) -> None:
        for effect in rule.effects:
            if isinstance(effect, UnlockFactEffect):
                if effect.fact_id not in fact_ids:
                    raise ValueError("unlock_fact must refer to a fact")
                continue

            if effect.variable not in self.initial_state:
                raise ValueError("rule effect must target a declared variable")
            variable_kind = _scalar_kind(self.initial_state[effect.variable])
            if isinstance(effect, IncrementEffect) and variable_kind is not int:
                raise ValueError("increment requires a numeric variable")
            if isinstance(effect, SetEffect) and variable_kind is not _scalar_kind(effect.value):
                raise ValueError("set requires a value matching the variable type")


class ProfessorInputs(Record):
    teaching_notes: str = ""
    learning_objectives: list[Text] = Field(default_factory=list)
    dilemma: str = ""
    extracted_pages: dict[PositiveInt, str] = Field(default_factory=dict)


class CaseDraft(Record):
    id: Id
    revision: NonnegativeInt
    status: Id
    source_version_id: Id | None = None
    published_version_id: Id | None = None
    professor_inputs: ProfessorInputs
    # Drafts can be incomplete while the professor is editing them.
    candidate: dict[str, JsonValue] | None = None


class Session(Record):
    id: Id
    secret_hash: Text
    case_version_id: Id
    active_branch_id: Id
    revision: NonnegativeInt


class BranchState(Record):
    status: Literal["active", "completed"]
    round_id: Id
    variables: dict[Id, Scalar]
    unlocked_fact_ids: list[Id]


class Branch(Record):
    id: Id
    session_id: Id
    parent_checkpoint_id: Id | None = None
    state: BranchState


class RoundCheckpoint(Record):
    id: Id
    branch_id: Id
    case_version_id: Id
    round_id: Id
    snapshot: BranchState
    # Zero represents a lineage with no visible events. Event sequences start at one.
    event_cursor: NonnegativeInt


class StudentMessage(Record):
    text: Text
    stakeholder_id: Id | None = None


DiscussionOutcome = Literal["no_eligible_stakeholder", "no_supported_response", "unavailable"]


class StakeholderReply(Record):
    stakeholder_id: Id
    text: Text
    fact_ids: list[Id]
    response_type: Literal["support", "challenge"] | None = None
    reply_to_id: Id | None = None
    discussion_outcome: DiscussionOutcome | None = None
    evidence_fallback: Literal[True] | None = None


class VariableChange(Record):
    variable: Id
    before: Scalar
    after: Scalar


class DecisionCommitted(Record):
    option_id: Id
    rationale: str
    explanation: Text
    variable_changes: list[VariableChange]
    newly_unlocked_fact_ids: list[Id]
    strategy: str | None = None


class EventRecord(Record):
    id: Id
    branch_id: Id
    sequence: PositiveInt
    round_id: Id
    timestamp: Text


class StudentMessageEvent(EventRecord):
    type: Literal["student_message"]
    payload: StudentMessage


class StakeholderReplyEvent(EventRecord):
    type: Literal["stakeholder_reply"]
    payload: StakeholderReply


class DecisionCommittedEvent(EventRecord):
    type: Literal["decision_committed"]
    payload: DecisionCommitted


class RoundOpenedEvent(EventRecord):
    type: Literal["round_opened"]
    payload: None = None


Event = Annotated[
    StudentMessageEvent | StakeholderReplyEvent | DecisionCommittedEvent | RoundOpenedEvent,
    Field(discriminator="type"),
]


class Command(Record):
    scope_type: Literal["session", "draft"]
    scope_id: Id
    request_id: Id
    request_hash: Text
    status: Literal["pending", "succeeded", "failed"]
    result: JsonValue = None
    error: JsonValue = None


class ModelUsage(Record):
    id: Id
    scope_type: Literal["session", "draft"]
    scope_id: Id
    request_id: Id
    operation: Id
    status: Literal["reserved", "reconciled", "uncertain", "released"]
    reserved_microusd: NonnegativeInt
    actual_microusd: NonnegativeInt | None = None
    input_tokens: NonnegativeInt | None = None
    output_tokens: NonnegativeInt | None = None
