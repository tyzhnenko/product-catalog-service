"""One-shot entrypoint: run `beanie migrate` against the database in the app settings.

Builds the connection string the way the app does, so credentials are escaped the same way. Extra arguments
(e.g. `--backward`) are passed on to `beanie migrate`.
"""

import sys

from beanie.executors.migrate import migrations

from src.db import build_connection_string
from src.settings import load_settings


def main() -> None:
    db = load_settings().db
    # The compose Mongo is standalone, so there are no transactions
    migrations(
        args=[
            "migrate",
            "-uri",
            build_connection_string(db),
            "-db",
            db.database,
            "-p",
            "migrations",
            "--no-use-transaction",
            *sys.argv[1:],
        ]
    )


if __name__ == "__main__":
    main()
