import argparse
import sqlite3
from pathlib import Path

from pydantic import ValidationError

from app.cases.schemas import CaseVersion
from app.storage.database import connect, initialize_database, write_transaction
from app.storage.repositories import CaseVersionConflict, insert_case_version


CURATED_FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "price_of_growth.json"


def seed_case(database: Path, fixture: Path = CURATED_FIXTURE) -> bool:
    case = CaseVersion.model_validate_json(fixture.read_bytes())
    initialize_database(database)
    with connect(database) as connection, write_transaction(connection):
        return insert_case_version(connection, case)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the curated case into a local SQLite database.")
    parser.add_argument("database", type=Path, help="Path to the application database")
    args = parser.parse_args()
    try:
        inserted = seed_case(args.database)
    except ValidationError as exc:
        parser.exit(1, f"Case fixture validation failed ({exc.error_count()} errors).\n")
    except CaseVersionConflict as exc:
        parser.exit(1, f"{exc}.\n")
    except (OSError, sqlite3.Error, RuntimeError):
        parser.exit(1, "Could not read the case fixture or initialize and seed the local database.\n")
    print("Curated case seeded." if inserted else "Curated case already seeded.")


if __name__ == "__main__":
    main()
