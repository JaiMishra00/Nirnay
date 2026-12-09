import json
import sqlite3

from app.models.schemas import ModelError


def find_command(
    connection: sqlite3.Connection, scope: str, scope_id: str, request_id: str, request_hash: str,
) -> str | None:
    existing = connection.execute(
        """SELECT request_hash, status, result_json, error_json FROM commands
           WHERE scope_type = ? AND scope_id = ? AND request_id = ?""",
        (scope, scope_id, request_id),
    ).fetchone()
    if existing is None:
        return None
    if existing["request_hash"] != request_hash:
        raise ModelError(409, "request_id_conflict", "That request ID was used with a different payload.")
    if existing["status"] == "pending":
        raise ModelError(409, "command_pending", "This request is already in progress.")
    if existing["status"] == "failed":
        raise ModelError(**json.loads(existing["error_json"]))
    return existing["result_json"]


def start_command(
    connection: sqlite3.Connection, scope: str, scope_id: str, request_id: str, request_hash: str,
) -> None:
    if connection.execute(
        """SELECT 1 FROM commands WHERE scope_type = ? AND scope_id = ? AND status = 'pending'""",
        (scope, scope_id),
    ).fetchone():
        raise ModelError(409, "scope_busy", "Another update is in progress. Try again when it finishes.")
    connection.execute(
        """INSERT INTO commands (scope_type, scope_id, request_id, request_hash, status)
           VALUES (?, ?, ?, ?, 'pending')""",
        (scope, scope_id, request_id, request_hash),
    )


def finish_command(
    connection: sqlite3.Connection, scope: str, scope_id: str, request_id: str, result: str,
) -> None:
    connection.execute(
        """UPDATE commands SET status = 'succeeded', result_json = ?
           WHERE scope_type = ? AND scope_id = ? AND request_id = ? AND status = 'pending'""",
        (result, scope, scope_id, request_id),
    )


def error_json(error: ModelError) -> str:
    return json.dumps({"status_code": error.status_code, "code": error.code, "message": str(error)})


def fail_command(
    connection: sqlite3.Connection, scope: str, scope_id: str, request_id: str, error: ModelError,
) -> None:
    connection.execute(
        """UPDATE commands SET status = 'failed', error_json = ?
           WHERE scope_type = ? AND scope_id = ? AND request_id = ? AND status = 'pending'""",
        (error_json(error), scope, scope_id, request_id),
    )


def reconcile_interrupted_commands(connection: sqlite3.Connection) -> None:
    error = ModelError(503, "command_interrupted", "The server restarted. Refresh to check the result before trying again.")
    connection.execute(
        "UPDATE commands SET status = 'failed', error_json = ? WHERE status = 'pending'",
        (error_json(error),),
    )
    connection.execute("UPDATE model_usage SET status = 'uncertain' WHERE status = 'reserved'")
