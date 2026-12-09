from dataclasses import dataclass
from typing import Literal, Protocol, Self

from pydantic import model_validator

from app.cases.schemas import Record


INSUFFICIENT_EVIDENCE = "I don't have enough approved evidence to answer that. Try asking about the case exhibits available in this round."


class ModelReply(Record):
    status: Literal["grounded", "insufficient_evidence"]
    reply: str
    fact_ids: list[str]

    @model_validator(mode="after")
    def check_reply(self) -> Self:
        self.reply = self.reply.strip()
        if not self.reply or len(self.reply) > 1200:
            raise ValueError("Expected a short, nonblank reply")
        if (self.status == "grounded") != bool(self.fact_ids):
            raise ValueError("Fact IDs are required only for grounded replies")
        if len(self.fact_ids) > 4 or len(set(self.fact_ids)) != len(self.fact_ids):
            raise ValueError("Expected at most four distinct fact IDs")
        return self


@dataclass(frozen=True)
class ModelAttempt:
    session_id: str
    request_id: str
    scope_type: str = "session"
    operation: str = "stakeholder"


@dataclass(frozen=True)
class ReplyInput:
    messages: tuple[tuple[str, str], ...]
    fact_ids: tuple[str, ...]


class ReplyModel(Protocol):
    def reply(self, input_: ReplyInput, attempt: ModelAttempt) -> ModelReply: ...


class ModelError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def invalid_reply() -> ModelError:
    return ModelError(503, "invalid_model_reply", "The stakeholder reply could not be validated.")
