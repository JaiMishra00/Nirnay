import json

import pytest

from app.cases.schemas import BranchState, CaseVersion, Fact, Source
from app.cases.seed import CURATED_FIXTURE
from app.retrieval.bm25 import rank_evidence
from app.retrieval.evidence import eligible_facts, released_facts


@pytest.fixture
def case() -> CaseVersion:
    return CaseVersion.model_validate_json(CURATED_FIXTURE.read_bytes())


@pytest.mark.parametrize(
    ("round_id", "unlocks", "can_retrieve"),
    [
        ("production-choice", [], False),
        ("production-choice", ["allocation-review"], False),
        ("market-response", [], False),
        ("market-response", ["allocation-review"], True),
    ],
)
def test_exact_match_requires_both_round_and_unlock(case, round_id, unlocks, can_retrieve):
    operations = next(person for person in case.stakeholders if person.id == "operations")
    locked = next(fact for fact in case.facts if fact.id == "allocation-review")
    state = BranchState(status="active", round_id=round_id, variables=case.initial_state, unlocked_fact_ids=unlocks)

    assert rank_evidence(locked.text, case.facts)[0].metadata["id"] == locked.id
    eligible = eligible_facts(case, state, operations)
    assert (locked.id in {fact.id for fact in eligible}) is can_retrieve
    ranked = rank_evidence(locked.text, eligible)
    assert (locked.id in {doc.metadata["id"] for doc in ranked}) is can_retrieve


def test_stakeholder_corpus_excludes_released_fact_outside_allowlist(case):
    operations = next(person for person in case.stakeholders if person.id == "operations")
    state = BranchState(
        status="active", round_id=case.rounds[0].id, variables=case.initial_state, unlocked_fact_ids=[]
    )
    assert [doc.metadata["id"] for doc in rank_evidence("exclusivity", released_facts(case, state))] == [
        "client-interviews",
    ]
    assert rank_evidence("exclusivity", eligible_facts(case, state, operations)) == []


def test_authored_alias_finds_exhibit_and_keeps_provenance(case):
    state = BranchState(
        status="active", round_id=case.rounds[0].id, variables=case.initial_state, unlocked_fact_ids=[]
    )
    facts = released_facts(case, state)
    pilot = next(fact for fact in facts if fact.id == "shift-pilot")
    assert "overtime" not in f"{pilot.title} {pilot.text}".casefold()

    document, = rank_evidence("What about OVERtime?", facts)
    assert document.metadata == {
        "id": pilot.id, "title": pilot.title, "text": pilot.text,
        "source": pilot.source.model_dump(exclude_none=True),
    }


@pytest.mark.parametrize("question", ["How did the quasars oscillate?", "What about it?"])
def test_no_match_returns_no_evidence(case, question):
    assert rank_evidence(question, case.facts) == []


def test_ties_use_fact_id_order_at_the_four_exhibit_cutoff():
    facts = [
        Fact(id=f"exhibit-{index}", title="Pilot", text="Training improves inspection.", keywords=[],
             source=Source(label="Pilot", page=index + 1), available_from_round="round-one")
        for index in range(6)
    ]
    for order in (facts, list(reversed(facts)), facts[2:] + facts[:2]):
        ranked = rank_evidence("training", order)
        assert [doc.metadata["id"] for doc in ranked] == [f"exhibit-{index}" for index in range(4)]
        assert [doc.metadata["source"]["page"] for doc in ranked] == [1, 2, 3, 4]


def test_ranked_evidence_stays_under_context_cap():
    facts = [
        Fact(id=f"exhibit-{index}", title="Pilot", text="Training " * 180, keywords=[],
             source=Source(label="Pilot"), available_from_round="round-one")
        for index in range(5)
    ]
    ranked = rank_evidence("training", facts)
    assert [doc.metadata["id"] for doc in ranked] == ["exhibit-0", "exhibit-1"]
    assert len(json.dumps([doc.metadata for doc in ranked], ensure_ascii=False)) <= 4000
