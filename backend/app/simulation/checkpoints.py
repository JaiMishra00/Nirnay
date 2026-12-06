from uuid import uuid4

from app.cases.schemas import Branch, RoundCheckpoint


def capture_round_checkpoint(
    branch: Branch, case_version_id: str, *, event_cursor: int
) -> RoundCheckpoint:
    """Capture the round opening through the caller's last visible event."""
    return RoundCheckpoint(
        id=str(uuid4()),
        branch_id=branch.id,
        case_version_id=case_version_id,
        round_id=branch.state.round_id,
        snapshot=branch.state.model_copy(deep=True),
        event_cursor=event_cursor,
    )
