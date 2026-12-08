from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from pydantic import StringConstraints, TypeAdapter, ValidationError

from app.cases.schemas import BranchState, CaseVersion, DecisionCommitted, Record, VariableChange
from app.models.schemas import ModelAttempt, ModelError
from app.simulation.rules import apply_rule_to_copy as evaluate_rule


@dataclass(frozen=True)
class DecisionNarrationInput:
    option_label: str
    rationale: str
    variable_changes: tuple[VariableChange, ...]
    newly_unlocked_fact_ids: tuple[str, ...]


DecisionNarrator = Callable[[DecisionNarrationInput, ModelAttempt], str]
_EXPLANATION = TypeAdapter(Annotated[str, StringConstraints(
    strict=True, strip_whitespace=True, min_length=1, max_length=1200,
)])


@dataclass(frozen=True)
class DecisionContext:
    case: CaseVersion
    state: BranchState
    attempt: ModelAttempt
    narrator: DecisionNarrator | None = None


class DecisionCandidate(Record):
    state: BranchState
    decision: DecisionCommitted


class DecisionState(TypedDict, total=False):
    round_id: str
    option_id: str
    rationale: str
    round_index: int
    option_index: int
    branch_state: dict
    decision: dict
    candidate: dict


def validate_round(state: DecisionState, runtime: Runtime[DecisionContext]) -> DecisionState:
    if runtime.context.state.status != "active":
        raise ModelError(409, "session_completed", "This session is complete.")
    if runtime.context.state.round_id == state["round_id"]:
        for index, round_ in enumerate(runtime.context.case.rounds):
            if round_.id == state["round_id"]:
                return {"round_index": index}
    raise ModelError(409, "round_mismatch", "Refresh the session and choose an option from the current round.")


def resolve_option(state: DecisionState, runtime: Runtime[DecisionContext]) -> DecisionState:
    round_ = runtime.context.case.rounds[state["round_index"]]
    for index, option in enumerate(round_.options):
        if option.id == state["option_id"]:
            return {"option_index": index}
    raise ModelError(422, "unknown_option", "Choose a published option from the current round.")


def apply_rule_to_copy(state: DecisionState, runtime: Runtime[DecisionContext]) -> DecisionState:
    context = runtime.context
    option = context.case.rounds[state["round_index"]].options[state["option_index"]]
    try:
        result = evaluate_rule(context.case, context.state, option.rule)
    except ValueError:
        raise ModelError(422, "invalid_rule_effect", "The published rule could not be applied to this state.") from None
    decision = DecisionCommitted(
        option_id=option.id, rationale=state["rationale"], explanation=option.rule.fallback_explanation,
        variable_changes=result.variable_changes, newly_unlocked_fact_ids=result.newly_unlocked_fact_ids,
    )
    return {"branch_state": result.candidate_state.model_dump(mode="json"), "decision": decision.model_dump(mode="json")}


def explain_candidate(state: DecisionState, runtime: Runtime[DecisionContext]) -> DecisionState:
    context = runtime.context
    if context.narrator is None:
        return {}
    option = context.case.rounds[state["round_index"]].options[state["option_index"]]
    decision = DecisionCommitted.model_validate(state["decision"])
    input_ = DecisionNarrationInput(
        option_label=option.label, rationale=decision.rationale,
        variable_changes=tuple(decision.variable_changes),
        newly_unlocked_fact_ids=tuple(decision.newly_unlocked_fact_ids),
    )
    try:
        explanation = _EXPLANATION.validate_python(context.narrator(input_, context.attempt))
    except (ModelError, TimeoutError, ValidationError):
        return {}
    return {"decision": {**state["decision"], "explanation": explanation}}


def return_candidate(state: DecisionState) -> DecisionState:
    return {"candidate": {"state": state["branch_state"], "decision": state["decision"]}}


_builder = StateGraph(DecisionState, context_schema=DecisionContext)
for _step in (validate_round, resolve_option, apply_rule_to_copy, explain_candidate, return_candidate):
    _builder.add_node(_step)
_builder.add_edge(START, "validate_round")
_builder.add_edge("validate_round", "resolve_option")
_builder.add_edge("resolve_option", "apply_rule_to_copy")
_builder.add_edge("apply_rule_to_copy", "explain_candidate")
_builder.add_edge("explain_candidate", "return_candidate")
_builder.add_edge("return_candidate", END)
decision_graph = _builder.compile()


def prepare_decision(context: DecisionContext, *, round_id: str, option_id: str, rationale: str) -> DecisionCandidate:
    # Keep student rationale and published case content out of external traces.
    with tracing_context(enabled=False):
        result = decision_graph.invoke({"round_id": round_id, "option_id": option_id, "rationale": rationale}, context=context)
    return DecisionCandidate.model_validate(result["candidate"])
