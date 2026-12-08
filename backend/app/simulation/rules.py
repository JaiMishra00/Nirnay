from dataclasses import dataclass

from app.cases.schemas import (
    BranchState,
    CaseVersion,
    IncrementEffect,
    Rule,
    UnlockFactEffect,
    VariableChange,
    _scalar_kind,
)


@dataclass(frozen=True)
class RuleResult:
    candidate_state: BranchState
    variable_changes: list[VariableChange]
    newly_unlocked_fact_ids: list[str]


def apply_rule_to_copy(case: CaseVersion, state: BranchState, rule: Rule) -> RuleResult:
    """Evaluate a selected rule in authored order, raising ValueError for invalid effects."""
    # Revalidate effects because Pydantic models and their lists are mutable.
    effects = Rule.model_validate(rule.model_dump(warnings=False)).effects
    candidate = state.model_copy(deep=True)
    fact_ids = {fact.id for fact in case.facts}
    variable_changes: list[VariableChange] = []
    newly_unlocked_fact_ids: list[str] = []

    for effect in effects:
        if isinstance(effect, UnlockFactEffect):
            if effect.fact_id not in fact_ids:
                raise ValueError("unlock_fact must refer to a fact in the published case")
            if effect.fact_id not in candidate.unlocked_fact_ids:
                candidate.unlocked_fact_ids.append(effect.fact_id)
                newly_unlocked_fact_ids.append(effect.fact_id)
            continue

        variable = effect.variable
        if variable not in case.initial_state:
            raise ValueError("rule effect must target a declared variable")
        variable_kind = _scalar_kind(case.initial_state[variable])
        if variable not in candidate.variables:
            raise ValueError("rule target is missing from the branch state")
        before = candidate.variables[variable]
        if _scalar_kind(before) is not variable_kind:
            raise ValueError("branch state value must match the declared variable type")

        if isinstance(effect, IncrementEffect):
            if type(before) not in (int, float):
                raise ValueError("increment requires a numeric variable")
            try:
                after = before + effect.value
            except OverflowError as exc:
                raise ValueError("increment result must be finite") from exc
        else:
            after = effect.value
            if _scalar_kind(after) is not variable_kind:
                raise ValueError("set requires a value matching the variable type")

        change = VariableChange(variable=variable, before=before, after=after)
        candidate.variables[variable] = change.after
        variable_changes.append(change)

    return RuleResult(candidate, variable_changes, newly_unlocked_fact_ids)
