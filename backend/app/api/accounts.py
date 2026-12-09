import sqlite3
from hashlib import scrypt, sha256
from hmac import compare_digest
from secrets import token_hex, token_urlsafe
from time import time
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import StringConstraints

from app.cases.schemas import Branch, BranchState, Record
from app.simulation.branches import read_lineage
from app.storage.database import connect, write_transaction
from app.storage.repositories import get_case_version


router = APIRouter(prefix="/account", tags=["accounts"])
COOKIE = "nirnay_login"
LOGIN_SECONDS = 7 * 24 * 60 * 60
Role = Literal["student", "professor"]
Username = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-zA-Z0-9_.-]{3,40}$")]


class Credentials(Record):
    username: Username
    password: str


class Login(Credentials):
    role: Role | None = None


class Registration(Credentials):
    role: Role
    class_code: Annotated[str, StringConstraints(max_length=20)] = ""


class Account(Record):
    id: str
    username: str
    role: Role
    class_code: str | None = None


class SavedSimulation(Record):
    session_id: str
    case_version_id: str
    title: str
    round_title: str
    status: Literal["active", "completed"]
    decisions: int
    rounds: int


class ClassActivity(Record):
    timestamp: str
    round_title: str
    action: str
    active: bool
    option: str | None = None


class ClassSimulation(SavedSimulation):
    rewinds: int
    activity: list[ClassActivity]


class ClassStudent(Record):
    username: str
    simulations: list[ClassSimulation]


def account_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def _token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def current_account(request: Request, connection: sqlite3.Connection) -> Account | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    row = connection.execute(
        """SELECT a.id, a.username, a.role, a.class_code
           FROM classroom_logins AS l JOIN classroom_accounts AS a ON a.id = l.account_id
           WHERE l.token_hash = ? AND l.expires_at > ?""",
        (_token_hash(token), int(time())),
    ).fetchone()
    return Account.model_validate(dict(row)) if row else None


def _password_hash(password: str, salt: bytes) -> str:
    return scrypt(password.encode(), salt=salt, n=16384, r=8, p=1).hex()


def _login(connection: sqlite3.Connection, request: Request, response: Response, account_id: str) -> None:
    token = token_urlsafe(32)
    now = int(time())
    connection.execute("DELETE FROM classroom_logins WHERE expires_at <= ?", (now,))
    if previous := request.cookies.get(COOKIE):
        connection.execute("DELETE FROM classroom_logins WHERE token_hash = ?", (_token_hash(previous),))
    connection.execute("INSERT INTO classroom_logins VALUES (?, ?, ?)", (_token_hash(token), account_id, now + LOGIN_SECONDS))
    response.set_cookie(COOKIE, token, max_age=LOGIN_SECONDS, httponly=True, samesite="strict")


@router.post("/register", status_code=201)
def register(payload: Registration, request: Request, response: Response) -> Account:
    if not 8 <= len(payload.password) <= 128:
        raise account_error(422, "invalid_password", "Use a password between 8 and 128 characters.")
    username = payload.username.lower()
    salt = bytes.fromhex(token_hex(16))
    password_hash = f"{salt.hex()}:{_password_hash(payload.password, salt)}"
    account = Account(id=str(uuid4()), username=username, role=payload.role,
                      class_code=token_hex(5).upper() if payload.role == "professor" else None)
    with connect(request.app.state.database_path) as connection, write_transaction(connection):
        if connection.execute("SELECT 1 FROM classroom_accounts WHERE username = ?", (username,)).fetchone():
            raise account_error(409, "username_taken", "That username is already in use.")
        professor_id = None
        if payload.role == "student" and payload.class_code.strip():
            professor = connection.execute(
                "SELECT id FROM classroom_accounts WHERE class_code = ? AND role = 'professor'",
                (payload.class_code.strip().upper(),),
            ).fetchone()
            if professor is None:
                raise account_error(422, "invalid_class_code", "That class code was not found.")
            professor_id = professor["id"]
        connection.execute(
            "INSERT INTO classroom_accounts VALUES (?, ?, ?, ?, ?, ?)",
            (account.id, username, password_hash, account.role, account.class_code, professor_id),
        )
        _login(connection, request, response, account.id)
    return account


@router.post("/login")
def login(payload: Login, request: Request, response: Response) -> Account:
    with connect(request.app.state.database_path) as connection:
        row = connection.execute("SELECT * FROM classroom_accounts WHERE username = ?", (payload.username.lower(),)).fetchone()
        salt, digest = row["password_hash"].split(":", 1) if row else ("0" * 32, "0" * 128)
        if len(payload.password) > 128 or not compare_digest(_password_hash(payload.password, bytes.fromhex(salt)), digest) or row is None:
            raise account_error(401, "invalid_login", "The username or password is incorrect.")
        if payload.role is not None and payload.role != row["role"]:
            raise account_error(403, "login_role_mismatch", "Choose the account type you registered with and sign in again.")
        with write_transaction(connection):
            _login(connection, request, response, row["id"])
        return Account(id=row["id"], username=row["username"], role=row["role"], class_code=row["class_code"])


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    if token := request.cookies.get(COOKIE):
        with connect(request.app.state.database_path) as connection, write_transaction(connection):
            connection.execute("DELETE FROM classroom_logins WHERE token_hash = ?", (_token_hash(token),))
    response.delete_cookie(COOKIE, httponly=True, samesite="strict")


@router.get("")
def get_account(request: Request) -> Account | None:
    with connect(request.app.state.database_path) as connection:
        return current_account(request, connection)


def _saved_rows(connection: sqlite3.Connection, account_id: str):
    return connection.execute(
        """SELECT s.id, s.case_version_id, b.id AS branch_id, b.parent_checkpoint_id, b.state_json
           FROM session_owners AS o JOIN sessions AS s ON s.id = o.session_id
           JOIN branches AS b ON b.id = s.active_branch_id
           WHERE o.account_id = ? ORDER BY o.rowid DESC""", (account_id,),
    )


def _progress(connection: sqlite3.Connection, row):
    case = get_case_version(connection, row["case_version_id"])
    branch = Branch(id=row["branch_id"], session_id=row["id"], parent_checkpoint_id=row["parent_checkpoint_id"],
                    state=BranchState.model_validate_json(row["state_json"]))
    checkpoints, chat, decisions = read_lineage(connection, branch, case.id)
    titles = {item.id: item.title for item in case.rounds}
    simulation = SavedSimulation(session_id=row["id"], case_version_id=case.id, title=case.title,
                                 round_title=titles[branch.state.round_id], status=branch.state.status,
                                 decisions=len(decisions), rounds=len(case.rounds))
    return simulation, case, titles, checkpoints, chat, decisions


@router.get("/simulations")
def saved_simulations(request: Request) -> list[SavedSimulation]:
    with connect(request.app.state.database_path) as connection, connection:
        connection.execute("BEGIN")
        account = current_account(request, connection)
        if account is None:
            raise account_error(401, "login_required", "Sign in to see saved simulations.")
        return [_progress(connection, row)[0] for row in _saved_rows(connection, account.id)]


@router.get("/class")
def class_progress(request: Request) -> list[ClassStudent]:
    with connect(request.app.state.database_path) as connection, connection:
        connection.execute("BEGIN")
        account = current_account(request, connection)
        if account is None or account.role != "professor":
            raise account_error(403, "professor_required", "Sign in as a professor to see class progress.")
        students = connection.execute(
            "SELECT id, username FROM classroom_accounts WHERE professor_id = ? ORDER BY username", (account.id,),
        )
        return [ClassStudent(username=student["username"], simulations=[
            _class_simulation(connection, row) for row in _saved_rows(connection, student["id"])
        ]) for student in students]


def _class_simulation(connection: sqlite3.Connection, row) -> ClassSimulation:
    simulation, case, titles, checkpoints, chat, decisions = _progress(connection, row)
    active_ids = {event.id for event in (*chat, *decisions)}
    active_openings = {(checkpoint.branch_id, checkpoint.event_cursor) for checkpoint in checkpoints}
    option_labels = {(round_.id, option.id): option.label for round_ in case.rounds for option in round_.options}
    labels = {"student_message": "Question sent", "stakeholder_reply": "Stakeholder replied",
              "decision_committed": "Decision committed", "round_opened": "Round opened"}
    events = connection.execute(
        """SELECT e.id, e.branch_id, e.sequence, e.round_id, e.type, e.timestamp,
                  CASE WHEN e.type = 'decision_committed' THEN json_extract(e.payload_json, '$.optionId') END AS option_id
           FROM events AS e JOIN branches AS b ON b.id = e.branch_id WHERE b.session_id = ?
           ORDER BY e.timestamp, e.branch_id, e.sequence""", (row["id"],),
    )
    activity = [ClassActivity(timestamp=event["timestamp"], round_title=titles[event["round_id"]],
                             action=labels[event["type"]], option=option_labels.get((event["round_id"], event["option_id"])),
                             active=event["id"] in active_ids or (event["branch_id"], event["sequence"]) in active_openings)
                for event in events]
    rewinds = connection.execute(
        """SELECT r.timestamp, c.round_id FROM rewind_events AS r JOIN branches AS b ON b.id = r.branch_id
           JOIN round_checkpoints AS c ON c.id = b.parent_checkpoint_id WHERE b.session_id = ?""", (row["id"],),
    ).fetchall()
    activity.extend(ClassActivity(timestamp=event["timestamp"], round_title=titles[event["round_id"]],
                                  action="Rewound", active=True) for event in rewinds)
    total_rewinds = connection.execute(
        "SELECT COUNT(*) FROM branches WHERE session_id = ? AND parent_checkpoint_id IS NOT NULL", (row["id"],),
    ).fetchone()[0]
    return ClassSimulation(**simulation.model_dump(), rewinds=total_rewinds,
                           activity=sorted(activity, key=lambda item: item.timestamp))
