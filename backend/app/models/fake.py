import json
from collections.abc import Callable

from app.models.schemas import EvidenceQuote, ModelAttempt, ModelReply, ReplyInput


ROLE_RECOMMENDATIONS = {
    "finance": "I'd check the costs and set a spending limit before committing.",
    "operations": "I'd verify staffing and quality controls before committing to an output target.",
}

SECOND_SHIFT_RECOMMENDATIONS = {
    "finance": "I'd set an overtime ceiling and check whether the projected gains justify the training and inspection costs.",
    "operations": "I'd protect training time and assign a dedicated inspection lead before promising higher output.",
}


class FakeReplyModel:
    def __init__(
        self, respond: Callable[[ReplyInput], ModelReply] | None = None, *, record_calls: bool = True
    ):
        self.respond = respond
        self.record_calls = record_calls
        self.calls: list[ReplyInput] = []

    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply:
        if self.record_calls:
            self.calls.append(input_)
        if self.respond is not None:
            return self.respond(input_)
        data = json.loads(input_.messages[-1][1])
        role = data["speaker"]["role"]
        fact = data["evidence"][0]
        evidence_text = fact["text"]
        role_key = role.casefold()
        recommendation = ROLE_RECOMMENDATIONS.get(role_key)
        if "second shift" in evidence_text.casefold():
            recommendation = SECOND_SHIFT_RECOMMENDATIONS.get(role_key, recommendation)
        reply = recommendation or f"From the {role} perspective, I'd start with this exhibit."
        return ModelReply(
            status="grounded",
            reply=reply,
            fact_ids=[fact["id"]],
            evidence_quotes=[EvidenceQuote(fact_id=fact["id"], quote=evidence_text[:900])],
        )
