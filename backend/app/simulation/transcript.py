import re
from string import punctuation

from app.cases.schemas import StudentMessageEvent, StakeholderReplyEvent
from app.simulation.sessions import SessionContext
from app.simulation.views import action_result


_MARKDOWN_PUNCTUATION = re.compile(f"[{re.escape(punctuation)}]")
_QUESTION_LIMIT = 3


def _markdown_text(text: str) -> str:
    # Keep each value on one line so input cannot open a new Markdown block.
    return _MARKDOWN_PUNCTUATION.sub(lambda match: "\\" + match[0], " ".join(text.split()))


def build_transcript(context: SessionContext) -> str:
    case = context.case
    lines = [f"# {_markdown_text(case.title)}", "", "## Decision transcript"]
    stakeholder_names = {person.id: person.display_name for person in case.stakeholders}
    facts = {fact.id: fact for fact in case.facts}
    for round_ in case.rounds:
        lines.extend(["", f"### {_markdown_text(round_.title)}", ""])
        chat = [event for event in context.chat_events if event.round_id == round_.id]
        consulted = dict.fromkeys(
            event.payload.stakeholder_id for event in chat
            if isinstance(event, StakeholderReplyEvent) and not event.payload.evidence_fallback
        )
        names = ", ".join(_markdown_text(stakeholder_names[id_]) for id_ in consulted)
        lines.append(f"**Stakeholders consulted:** {names or 'None'}")
        questions = [event.payload.text for event in chat if isinstance(event, StudentMessageEvent)]
        lines.extend(["", "**Representative student questions**", ""])
        lines.extend(f"- {_markdown_text(question)}" for question in questions[:_QUESTION_LIMIT])
        if not questions:
            lines.append("None recorded.")

        for event in chat:
            if not isinstance(event, StakeholderReplyEvent) or not event.payload.evidence_fallback:
                continue
            for fact_id in event.payload.fact_ids:
                fact = facts[fact_id]
                source = _markdown_text(fact.source.label)
                page = f", p. {fact.source.page}" if fact.source.page else ""
                lines.extend(["", f"**Case evidence · stakeholder reply unavailable:** "
                              f"{_markdown_text(fact.title)} ({source}{page})"])

        for event in context.decision_events:
            if event.round_id != round_.id:
                continue
            result = action_result(case, event)
            lines.extend(["", f"**Decision:** {_markdown_text(result.option_label)}", ""])
            if event.payload.strategy is not None:
                lines.extend([f"**Proposed strategy:** {_markdown_text(event.payload.strategy)}", ""])
            lines.extend([
                f"**Rationale:** {_markdown_text(event.payload.rationale)}", "",
                f"**Outcome:** {_markdown_text(result.explanation)}",
            ])
            if result.effects:
                lines.append("")
                lines.extend(f"- {_markdown_text(effect)}" for effect in result.effects)

    return "\n".join(lines) + "\n"
