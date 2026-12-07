import json
from collections.abc import Callable

from app.models.schemas import ModelAttempt, ModelReply, ReplyInput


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
        return ModelReply(
            status="grounded",
            reply=f"From the {role} perspective, I'd start with this exhibit: {fact['text'][:900]}",
            fact_ids=[fact["id"]],
        )
