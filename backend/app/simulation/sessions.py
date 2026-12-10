import sqlite3
from dataclasses import dataclass, replace
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from uuid import uuid4

from app.cases.schemas import Branch, BranchState, CaseVersion, DecisionCommittedEvent, RoundCheckpoint, Session
from app.simulation.activity import read_session_events
from app.simulation.branches import read_lineage
from app.simulation.checkpoints import capture_round_checkpoint
from app.storage.chat_events import ChatEvent
from app.storage.database import write_transaction
from app.storage.repositories import (
    get_case_version,
    insert_round_checkpoint,
)


class CaseVersionNotFound(LookupError):
    pass


class AssignmentNotFound(LookupError):
    pass


class InvalidSessionAccess(PermissionError):
    pass


@dataclass(frozen=True)
class SessionContext:
    session: Session
    branch: Branch
    case: CaseVersion
    checkpoints: tuple[RoundCheckpoint, ...]
    chat_events: tuple[ChatEvent, ...] = ()
    decision_events: tuple[DecisionCommittedEvent, ...] = ()
    rewinds: tuple[tuple[str, str], ...] = ()
    activity_events: tuple[sqlite3.Row, ...] = ()


def create_session(
    connection: sqlite3.Connection, case_version_id: str, owner_id: str | None = None,
    assignment_id: str | None = None,
) -> tuple[SessionContext, str | None]:
    with write_transaction(connection):
        if assignment_id is not None:
            assignment = connection.execute(
                """SELECT attempt.session_id FROM class_assignments a
                   JOIN classroom_accounts student ON student.professor_id = a.professor_id
                   LEFT JOIN assignment_sessions attempt ON attempt.assignment_id = a.id AND attempt.student_id = student.id
                   WHERE a.id = ? AND a.case_version_id = ? AND student.id = ? AND student.role = 'student'""",
                (assignment_id, case_version_id, owner_id),
            ).fetchone()
            if assignment is None:
                raise AssignmentNotFound
            if assignment["session_id"] is not None:
                return _read_authorized_session(connection, assignment["session_id"], "", owner_id), None
        case = get_case_version(connection, case_version_id)
        if case is None:
            raise CaseVersionNotFound

        access_secret = token_urlsafe(32)
        session = Session(
            id=str(uuid4()),
            secret_hash=_hash_secret(access_secret),
            case_version_id=case.id,
            active_branch_id=str(uuid4()),
            revision=0,
        )
        branch = Branch(
            id=session.active_branch_id,
            session_id=session.id,
            state=_opening_state(case),
        )
        checkpoint = capture_round_checkpoint(branch, case.id, event_cursor=0)

        connection.execute(
            """
            INSERT INTO sessions (id, secret_hash, case_version_id, active_branch_id, revision)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session.id,
                session.secret_hash,
                session.case_version_id,
                session.active_branch_id,
                session.revision,
            ),
        )
        connection.execute(
            "INSERT INTO branches (id, session_id, state_json) VALUES (?, ?, ?)",
            (branch.id, session.id, branch.state.model_dump_json(by_alias=True)),
        )
        insert_round_checkpoint(connection, checkpoint)
        if owner_id is not None:
            connection.execute("INSERT INTO session_owners (session_id, account_id) VALUES (?, ?)",
                               (session.id, owner_id))

        if assignment_id is not None:
            connection.execute("INSERT INTO assignment_sessions VALUES (?, ?, ?)",
                               (assignment_id, owner_id, session.id))

    return SessionContext(session, branch, case, (checkpoint,)), access_secret if assignment_id is None else None


def load_authorized_session(
    connection: sqlite3.Connection, session_id: str, access_secret: str = "", owner_id: str | None = None,
) -> SessionContext:
    # Read the revision and its timeline from the same database snapshot.
    with connection:
        connection.execute("BEGIN")
        context = _read_authorized_session(connection, session_id, access_secret, owner_id)
    if not _needs_opening_checkpoint(context):
        return context

    # Sessions created before checkpoints were added can still be in their opening state.
    with write_transaction(connection):
        context = _read_authorized_session(connection, session_id, access_secret, owner_id)
        if not _needs_opening_checkpoint(context):
            return context
        checkpoint = capture_round_checkpoint(context.branch, context.case.id, event_cursor=0)
        insert_round_checkpoint(connection, checkpoint)
        return replace(context, checkpoints=(checkpoint,))


def _read_authorized_session(
    connection: sqlite3.Connection, session_id: str, access_secret: str, owner_id: str | None,
) -> SessionContext:
    row = connection.execute(
        """
        SELECT s.id, s.secret_hash, s.case_version_id, s.active_branch_id, s.revision,
               b.parent_checkpoint_id, b.state_json, o.account_id
        FROM sessions AS s
        JOIN branches AS b ON b.id = s.active_branch_id AND b.session_id = s.id
        LEFT JOIN session_owners AS o ON o.session_id = s.id
        WHERE s.id = ?
        """,
        (session_id,),
    ).fetchone()
    if row is None:
        raise InvalidSessionAccess
    if row["account_id"] is not None:
        authorized = row["account_id"] == owner_id
    else:
        authorized = compare_digest(row["secret_hash"], _hash_secret(access_secret))
    if not authorized:
        raise InvalidSessionAccess

    session = Session(
        id=row["id"],
        secret_hash=row["secret_hash"],
        case_version_id=row["case_version_id"],
        active_branch_id=row["active_branch_id"],
        revision=row["revision"],
    )
    branch = Branch(
        id=session.active_branch_id,
        session_id=session.id,
        parent_checkpoint_id=row["parent_checkpoint_id"],
        state=BranchState.model_validate_json(row["state_json"]),
    )
    case = get_case_version(connection, session.case_version_id)
    if case is None:
        raise RuntimeError("Session references a missing published case version")
    checkpoints, chat, decisions = read_lineage(connection, branch, case.id)
    rewinds = connection.execute(
        """SELECT r.timestamp, c.round_id FROM rewind_events AS r JOIN branches AS b ON b.id = r.branch_id
           JOIN round_checkpoints AS c ON c.id = b.parent_checkpoint_id WHERE b.session_id = ? ORDER BY r.timestamp""",
        (session.id,),
    )
    return SessionContext(session, branch, case, checkpoints, chat, decisions,
                          tuple((item["timestamp"], item["round_id"]) for item in rewinds),
                          read_session_events(connection, session.id))


def _opening_state(case: CaseVersion) -> BranchState:
    return BranchState(
        status="active",
        round_id=case.rounds[0].id,
        variables=case.initial_state,
        unlocked_fact_ids=[],
    )


def _needs_opening_checkpoint(context: SessionContext) -> bool:
    return (
        not context.checkpoints
        and context.session.revision == 0
        and context.branch.parent_checkpoint_id is None
        and context.branch.state == _opening_state(context.case)
    )


def _hash_secret(secret: str) -> str:
    return sha256(secret.encode("utf-8")).hexdigest()
