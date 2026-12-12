"""Cross-check the warehouse before commit or as an independent health check."""

import logging
from pathlib import Path

from sqlalchemy import Connection, create_engine

from .config import database_url


def assert_quality(conn: Connection) -> None:
    query = Path("sql/quality.sql").read_text(encoding="utf-8")
    failures = conn.exec_driver_sql(query).scalars().all()
    if failures:
        raise ValueError("Quality checks failed: " + ", ".join(failures))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with create_engine(database_url(), hide_parameters=True).connect() as connection:
        assert_quality(connection)
        logging.info("Warehouse reconciliation passed")
