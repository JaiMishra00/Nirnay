import argparse
import sqlite3
from pathlib import Path

from pydantic import ValidationError

from app.cases.schemas import CaseVersion
from app.storage.database import connect, initialize_database, write_transaction
from app.storage.repositories import CaseVersionConflict, insert_case_version


CURATED_FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "price_of_growth.json"
CLASSROOM_CASES = CURATED_FIXTURE.parents[2] / "data" / "classroom-cases"


def seed_case(database: Path, fixture: Path = CURATED_FIXTURE) -> bool:
    case = CaseVersion.model_validate_json(fixture.read_bytes())
    initialize_database(database)
    with connect(database) as connection, write_transaction(connection):
        return insert_case_version(connection, case)


def seed_library(database: Path, classroom_cases: Path = CLASSROOM_CASES) -> int:
    cases = []
    for fixture in [CURATED_FIXTURE, *sorted(classroom_cases.glob("*.json"))]:
        try:
            cases.append(CaseVersion.model_validate_json(fixture.read_bytes()))
        except (OSError, ValidationError):
            raise ValueError(f"Could not load case package {fixture.name}.") from None
    initialize_database(database)
    with connect(database) as connection, write_transaction(connection):
        return sum(insert_case_version(connection, case) for case in cases)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the curated case into a local SQLite database.")
    parser.add_argument("database", type=Path, help="Path to the application database")
    args = parser.parse_args()
    try:
        inserted = seed_library(args.database)
    except (CaseVersionConflict, ValueError) as exc:
        parser.exit(1, f"{exc}.\n")
    except (OSError, sqlite3.Error, RuntimeError):
        parser.exit(1, "Could not read the case fixture or initialize and seed the local database.\n")
    print(f"Added {inserted} case versions to the library.")


if __name__ == "__main__":
    main()
