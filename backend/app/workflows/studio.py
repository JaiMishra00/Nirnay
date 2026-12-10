from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from langsmith import tracing_context

from app.cases.drafts import get_draft, publish_case, save_candidate, validate_candidate
from app.cases.schemas import CaseDraft, CaseVersion
from app.models.schemas import ModelAttempt, ModelError
from app.storage.database import connect, write_transaction
from app.storage.repositories import get_case_version


StudioModel = Callable[[CaseDraft, ModelAttempt], CaseVersion]


def fake_studio_model(draft: CaseDraft, attempt: ModelAttempt) -> CaseVersion:
    inputs = draft.professor_inputs
    facts = [
        {
            "id": f"page-{number}", "title": f"Case exhibit · page {number}", "text": text[:1000],
            "keywords": ["evidence", "exhibit", "case"], "source": {"label": "Uploaded case", "page": number},
            "availableFromRound": "initial-decision",
        }
        for number, text in list(inputs.extracted_pages.items())[:4]
    ]
    return validate_candidate(draft, {
        "title": "Uploaded case",
        "brief": "Review the supplied case exhibits and recommend a response to the decision dilemma.",
        "publicDilemma": inputs.dilemma,
        "facts": facts,
        "stakeholders": [{
            "id": person_id, "displayName": name, "role": role, "persona": stance,
            "templates": [template], "evidenceIds": [fact["id"] for fact in facts],
            "behavior": {"objectives": objective, "startingStance": stance,
                         "changeMindIf": "The student identifies a supporting case exhibit.",
                         "decisionAuthority": "Advise the student."},
        } for person_id, name, role, template, objective, stance in (
            ("advisor", "Case advisor", "Strategy", "Risk Controller",
             "Test the assumptions behind the proposed decision.", "Ask for evidence before supporting a decision."),
            ("finance", "Finance lead", "Finance", "Financial Guardian",
             "Protect financial stability.", "Ask for a financial justification before backing the proposal."),
            ("operations", "Operations lead", "Operations", "Operational Realist",
             "Keep the proposal feasible for staff and operations.", "Ask who will own implementation."),
        )],
        "defaultStakeholderId": "advisor",
        "initialState": {"decision": "undecided"},
        "rounds": [{
            "id": "initial-decision", "title": "Initial decision", "brief": inputs.dilemma,
            "options": [{
                "id": option_id, "label": label, "description": explanation,
                "rule": {
                    "id": f"rule-{option_id}", "effects": [{"op": "set", "variable": "decision", "value": option_id}],
                    "fallbackExplanation": explanation,
                },
            } for option_id, label, explanation in (
                ("proceed", "Proceed with the proposal", "The team proceeds and monitors the outcome."),
                ("investigate", "Investigate before committing", "The team gathers further evidence before committing."),
            )],
        }],
    })


@dataclass(frozen=True)
class StudioContext:
    database: Path
    model: StudioModel
    attempt: ModelAttempt


class StudioState(TypedDict, total=False):
    draft_id: str
    approved_revision: int
    published_id: str


def prepare_review(state: StudioState, runtime: Runtime[StudioContext]) -> StudioState:
    context = runtime.context
    with connect(context.database) as connection:
        draft = get_draft(connection, state["draft_id"])
        if draft.status == "review":
            return {}
        if draft.status != "intake":
            raise ModelError(409, "draft_not_ready", "This draft cannot be generated again.")
        source = get_case_version(connection, draft.source_version_id) if draft.source_version_id else None

    if source is None:
        proposal = context.model(draft, context.attempt)
    else:
        proposal = source.model_copy(update={"public_dilemma": draft.professor_inputs.dilemma.strip()})
    candidate = validate_candidate(draft, proposal.model_dump(mode="json", by_alias=True))
    with connect(context.database) as connection, write_transaction(connection):
        save_candidate(connection, draft, candidate, draft.professor_inputs)
    return {}


def await_review(state: StudioState) -> StudioState:
    approved = interrupt({"draftId": state["draft_id"], "status": "review"})
    return {"approved_revision": approved}


def publish_version(state: StudioState, runtime: Runtime[StudioContext]) -> StudioState:
    published = publish_case(runtime.context.database, state["draft_id"], state["approved_revision"])
    return {"published_id": published.id}


_builder = StateGraph(StudioState, context_schema=StudioContext)
_builder.add_node("prepare_review", prepare_review)
_builder.add_node("await_review", await_review)
_builder.add_node("publish_version", publish_version)
_builder.add_edge(START, "prepare_review")
_builder.add_edge("prepare_review", "await_review")
_builder.add_edge("await_review", "publish_version")
_builder.add_edge("publish_version", END)


async def run_studio(
    context: StudioContext, draft_id: str, approved_revision: int | None = None,
) -> dict:
    config = {"configurable": {"thread_id": draft_id}}
    async with AsyncSqliteSaver.from_conn_string(str(context.database) + ".studio.sqlite") as saver:
        graph = _builder.compile(checkpointer=saver)
        with tracing_context(enabled=False):
            snapshot = await graph.aget_state(config)
            if approved_revision is None:
                if snapshot.next == ("await_review",) and any(task.interrupts for task in snapshot.tasks):
                    return snapshot.values
                if not snapshot.values:
                    return await graph.ainvoke({"draft_id": draft_id}, config, context=context)
                return await graph.ainvoke(None, config, context=context)

            if snapshot.next in (("prepare_review",), ("await_review",)) and not any(
                task.interrupts for task in snapshot.tasks
            ):
                # The draft row may already be committed even if the review interrupt was not checkpointed.
                await graph.ainvoke(None, config, context=context)
                snapshot = await graph.aget_state(config)
            if snapshot.next == ("await_review",) and any(task.interrupts for task in snapshot.tasks):
                return await graph.ainvoke(Command(resume=approved_revision), config, context=context)
            if snapshot.next == ("publish_version",) and snapshot.values.get("approved_revision") == approved_revision:
                return await graph.ainvoke(None, config, context=context)
            if not snapshot.next and snapshot.values.get("published_id"):
                return snapshot.values
            raise ModelError(409, "draft_not_ready", "Generate the draft before approving it.")
