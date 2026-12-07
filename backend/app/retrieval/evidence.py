from app.cases.schemas import BranchState, CaseVersion, Fact, Stakeholder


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


def eligible_facts(case: CaseVersion, state: BranchState, speaker: Stakeholder) -> list[Fact]:
    allowed = set(speaker.evidence_ids)
    return [fact for fact in released_facts(case, state) if fact.id in allowed]
