import pytest

from app.cases.schemas import BranchState, CaseVersion, Rule, VariableChange
from app.cases.seed import CURATED_FIXTURE
from app.simulation.rules import apply_rule_to_copy


@pytest.fixture
def case() -> CaseVersion:
    return CaseVersion.model_validate_json(CURATED_FIXTURE.read_bytes())


@pytest.fixture
def state(case: CaseVersion) -> BranchState:
    return BranchState(
        status="active",
        round_id=case.rounds[0].id,
        variables=case.initial_state,
        unlocked_fact_ids=[],
    )


def test_second_shift_is_repeatable_and_leaves_inputs_unchanged(
    case: CaseVersion, state: BranchState
) -> None:
    rule = case.rounds[0].options[0].rule
    original = state.model_copy(deep=True)

    result = apply_rule_to_copy(case, state, rule)

    assert result == apply_rule_to_copy(case, state, rule)
    assert result.candidate_state.variables == {
        "capacityIndex": 112, "waitlistWeeks": 8, "allocationPolicy": "standard",
    }
    assert result.candidate_state.round_id == original.round_id
    assert result.candidate_state.status == original.status
    assert result.variable_changes == [
        VariableChange(variable="capacityIndex", before=100, after=112),
        VariableChange(variable="waitlistWeeks", before=12, after=8),
    ]
    assert result.newly_unlocked_fact_ids == ["allocation-review"]
    assert result.candidate_state.unlocked_fact_ids == ["allocation-review"]
    assert state == original
    assert case.initial_state == original.variables


def test_effects_use_current_values_and_unlocks_are_reported_once(
    case: CaseVersion, state: BranchState
) -> None:
    state.variables["allocationPolicy"] = "limited"
    rule = Rule.model_validate({
        "id": "test-rule",
        "fallbackExplanation": "Test outcome",
        "effects": [
            {"op": "set", "variable": "allocationPolicy", "value": "verified-output"},
            {"op": "set", "variable": "capacityIndex", "value": 105.5},
            {"op": "increment", "variable": "capacityIndex", "value": 2},
            {"op": "unlock_fact", "factId": "allocation-review"},
            {"op": "unlock_fact", "factId": "allocation-review"},
        ],
    })

    result = apply_rule_to_copy(case, state, rule)

    assert result.variable_changes == [
        VariableChange(variable="allocationPolicy", before="limited", after="verified-output"),
        VariableChange(variable="capacityIndex", before=100, after=105.5),
        VariableChange(variable="capacityIndex", before=105.5, after=107.5),
    ]
    assert result.candidate_state.variables["capacityIndex"] == 107.5
    assert result.candidate_state.unlocked_fact_ids == ["allocation-review"]
    assert result.newly_unlocked_fact_ids == ["allocation-review"]

    repeated = apply_rule_to_copy(case, result.candidate_state, rule)
    assert repeated.newly_unlocked_fact_ids == []
    assert repeated.candidate_state.unlocked_fact_ids == ["allocation-review"]


@pytest.mark.parametrize(
    ("effect", "message"),
    [
        ({"op": "multiply", "variable": "capacityIndex", "value": 2}, "union_tag_invalid"),
        ({"op": "unlock_fact", "factId": "missing"}, "refer to a fact"),
        ({"op": "increment", "variable": "undeclared", "value": 1}, "declared variable"),
        ({"op": "increment", "variable": "allocationPolicy", "value": 1}, "numeric variable"),
        ({"op": "increment", "variable": "capacityIndex", "value": True}, "validation errors"),
        ({"op": "set", "variable": "capacityIndex", "value": True}, "matching the variable type"),
        ({"op": "set", "variable": "capacityIndex", "value": float("inf")}, "finite number"),
    ],
)
def test_invalid_effect_is_rejected_without_changing_state(
    case: CaseVersion, state: BranchState, effect: dict, message: str
) -> None:
    original = state.model_copy(deep=True)
    rule = case.rounds[0].options[0].rule
    # Bypass schema validation to exercise the engine's own boundary.
    invalid = rule.model_copy(update={"effects": [*rule.effects, effect]})

    with pytest.raises(ValueError, match=message):
        apply_rule_to_copy(case, state, invalid)

    assert state == original


@pytest.mark.parametrize("value", [1e308, 10**400])
def test_increment_rejects_nonfinite_results(
    case: CaseVersion, state: BranchState, value: int | float
) -> None:
    state.variables["capacityIndex"] = value
    rule = Rule.model_validate({
        "id": "overflow",
        "fallbackExplanation": "Test outcome",
        "effects": [{"op": "increment", "variable": "capacityIndex", "value": 1e308}],
    })

    with pytest.raises(ValueError, match="finite"):
        apply_rule_to_copy(case, state, rule)

    assert state.variables["capacityIndex"] == value
