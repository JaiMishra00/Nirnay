import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from time import monotonic, sleep


SCHEMA_PATH = Path(__file__).with_name("schema.sql")
BUSY_TIMEOUT_MS = 5000


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    # Explicit transactions let callers group related repository writes.
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        connection.execute("PRAGMA foreign_keys = ON")
        # REPLACE also has to honor the published-version delete trigger.
        connection.execute("PRAGMA recursive_triggers = ON")
        yield connection


@contextmanager
def write_transaction(connection: sqlite3.Connection) -> Iterator[None]:
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def initialize_database(path: Path) -> None:
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect(path) as connection:
        _enable_wal(connection)
        # executescript manages the schema as one transaction, including on first run.
        connection.executescript(f"BEGIN IMMEDIATE;\n{schema}\nCOMMIT;")


def _enable_wal(connection: sqlite3.Connection) -> None:
    # Changing journal mode on a new file can return SQLITE_BUSY immediately.
    deadline = monotonic() + BUSY_TIMEOUT_MS / 1000
    while True:
        try:
            journal_mode = connection.execute("PRAGMA journal_mode = WAL").fetchone()[0]
            break
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY or monotonic() >= deadline:
                raise
            sleep(0.02)

    if journal_mode != "wal":
        raise RuntimeError("The application database requires SQLite WAL mode")
