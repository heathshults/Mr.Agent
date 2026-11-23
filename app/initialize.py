"""Initialise the PostgreSQL schema (checkpoint tables + long-term memory table)."""

import os

from app.persistence import create_persistence


def main() -> None:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL to a PostgreSQL connection string.")
    persistence = create_persistence(database_url)
    persistence.close()
    print("PostgreSQL schema is ready.")


if __name__ == "__main__":
    main()
