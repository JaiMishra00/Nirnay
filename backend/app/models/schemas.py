from dataclasses import dataclass
from typing import Literal, Protocol, Self

from pydantic import model_validator

from app.cases.schemas import Record


INSUFFICIENT_EVIDENCE = "I don't have enough approved evidence to answer that. Try asking about the case exhibits available in this round."


class ModelReply(Record):
    kind: Literal["perspective", "support", "challenge", "insufficient_evidence"]
    fact_ids: list[str]

    @model_validator(mode="after")
    def check_reply(self) -> Self:
        if (self.kind != "insufficient_evidence") != bool(self.fact_ids):
            raise ValueError("Evidence IDs are required only for a contribution")
        if len(self.fact_ids) > 2 or len(set(self.fact_ids)) != len(self.fact_ids):
            raise ValueError("Expected at most two distinct evidence IDs")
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


class InvalidDraftResponse(ModelError):
    def __init__(self, issues: list[str]):
        super().__init__(503, "invalid_draft_response",
                         "The model returned an incomplete case draft. Your upload is saved. Try Generate draft again.")
        self.issues = issues


class InvalidModelReply(ModelError):
    def __init__(self, reason: str):
        super().__init__(503, "invalid_model_reply", "The stakeholder reply could not be validated.")
        self.reason = reason


def invalid_reply(reason: str = "invalid_provider_output") -> InvalidModelReply:
    return InvalidModelReply(reason)
