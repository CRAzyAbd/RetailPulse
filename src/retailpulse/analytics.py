"""Export SQL results from one consistent, read-only database snapshot."""

import csv
import logging
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .config import database_url


def export(engine: Engine, destination: Path) -> None:
    queries = sorted(Path("sql/analytics").glob("*.sql"))
    if not queries:
        raise ValueError("No analytics queries found")
    destination.mkdir(parents=True)
    with engine.begin() as conn:
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        for path in queries:
            result = conn.execute(text(path.read_text(encoding="utf-8")))
            with (destination / f"{path.stem}.csv").open("x", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(result.keys())
                count = 0
                for count, row in enumerate(result, start=1):
                    writer.writerow(row)
            logging.info("%s: %d rows", path.stem, count)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    folder = Path("data/processed") / f"analytics-{uuid4().hex[:8]}"
    try:
        export(
            create_engine(
                database_url(), hide_parameters=True, connect_args={"connect_timeout": 5}
            ),
            folder,
        )
    except (OSError, ValueError, SQLAlchemyError) as exc:
        logging.error("Export failed (%s). Check database, settings and SQL.", type(exc).__name__)
        raise SystemExit(1)
    logging.info("Results in %s", folder)
