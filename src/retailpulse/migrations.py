"""Apply ordered SQL migrations inside the same lock as batch writers."""

import hashlib
import logging
from pathlib import Path

from sqlalchemy import Connection, create_engine, text

from .config import database_url


def migrate(conn: Connection, directory: Path = Path("sql/migrations")) -> None:
    conn.execute(text("SELECT pg_advisory_xact_lock(748321)"))
    if not conn.scalar(text("SELECT to_regclass('public.schema_migrations')")):
        conn.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version text PRIMARY KEY, sha256 text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    applied = dict(
        conn.exec_driver_sql("SELECT version, sha256 FROM schema_migrations ORDER BY version").all()
    )
    paths = sorted(directory.glob("*.sql"))
    if not paths or list(applied) != [p.name for p in paths[: len(applied)]]:
        raise ValueError("Missing or reordered schema migrations")
    for path in paths:
        sql = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(sql.encode()).hexdigest()
        if path.name in applied:
            if digest != applied[path.name]:
                raise ValueError(f"Applied migration changed: {path.name}")
            continue
        logging.info("Applying %s", path.name)
        conn.exec_driver_sql(sql, execution_options={"no_parameters": True})
        conn.execute(
            text("""
            INSERT INTO schema_migrations(version, sha256) VALUES (:version, :digest)
        """),
            {"version": path.name, "digest": digest},
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with create_engine(database_url(), hide_parameters=True).begin() as connection:
        migrate(connection)
