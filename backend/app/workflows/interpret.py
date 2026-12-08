import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Self

from langsmith import tracing_context
from pydantic import ValidationError, model_validator

from app.cases.schemas import Id, Record
from app.models.schemas import ModelAttempt, ModelError
from app.simulation.sessions import SessionContext
from app.simulation.views import PublicOption


class StrategyMapping(Record):
    status: Literal["mapped", "ambiguous", "unsupported"]
    option_id: Id | None = None

    @model_validator(mode="after")
    def validate_option_id(self) -> Self:
        if (self.status == "mapped") != (self.option_id is not None):
            raise ValueError("An option ID is required only for a mapped strategy")
        return self


@dataclass(frozen=True)
class StrategyInput:
    case_id: str
    strategy: str
    options: tuple[PublicOption, ...]


StrategyInterpreter = Callable[[StrategyInput, ModelAttempt], StrategyMapping]

_CURATED_PHRASES = {
    "add-second-shift": ("second shift", "two shifts"),
    "keep-single-shift": ("single shift", "one shift", "narrow dealer allocations"),
    "cap-to-verified-output": ("verified output", "inspected output", "cap orders"),
    "reserve-new-client-slots": ("new client slots", "first time buyers", "reserve slots"),
}


def _words(text: str) -> str:
    normalized = re.sub(r"\b\w+n['’]t\b", "not", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", normalized))


def fake_interpreter(input_: StrategyInput, _attempt: ModelAttempt) -> StrategyMapping:
    """Recognize published labels and a few curated phrases for the local demo."""
    strategy = f" {_words(input_.strategy)} "
    aliases = _CURATED_PHRASES if input_.case_id == "price-of-growth" else {}
    matches = [
        option.id for option in input_.options
        if any(
            f" {phrase} " in strategy
            for text in (option.id, option.label, *aliases.get(option.id, ()))
            if (phrase := _words(text))
        )
    ]
    if len(matches) > 1:
        return StrategyMapping(status="ambiguous")
    if not matches or {"not", "never", "avoid", "without", "instead"}.intersection(strategy.split()):
        return StrategyMapping(status="unsupported")
    return StrategyMapping(status="mapped", option_id=matches[0])


def interpret_strategy(
    context: SessionContext, strategy: str, attempt: ModelAttempt, interpreter: StrategyInterpreter,
) -> StrategyMapping:
    round_ = next(item for item in context.case.rounds if item.id == context.branch.state.round_id)
    input_ = StrategyInput(
        context.case.case_id, strategy,
        tuple(PublicOption(id=option.id, label=option.label, description=option.description) for option in round_.options),
    )
    try:
        # Keep the strategy out of external tracing, including when a model is injected.
        with tracing_context(enabled=False):
            output = interpreter(input_, attempt)
        fields = output.model_dump(warnings=False) if isinstance(output, StrategyMapping) else output
        mapping = StrategyMapping.model_validate(fields)
        if mapping.status != "mapped" or any(option.id == mapping.option_id for option in round_.options):
            return mapping
    except ValidationError:
        pass
    except TimeoutError:
        raise ModelError(503, "provider_timeout", "Strategy interpretation timed out.") from None
    raise ModelError(503, "invalid_strategy_mapping", "The strategy mapping could not be validated.")
