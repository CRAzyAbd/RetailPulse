"""Profile reviewed read-only queries, with one warm-up and five samples."""

import json
from pathlib import Path
from statistics import median
from uuid import uuid4

from sqlalchemy import create_engine

from retailpulse.config import database_url


def profile(conn, path: Path, folder: Path):
    query = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + path.read_text(encoding="utf-8")
    conn.exec_driver_sql(query)
    plans = [conn.exec_driver_sql(query).scalar_one()[0] for _ in range(5)]
    (folder / path.with_suffix(".json").name).write_text(json.dumps(plans, indent=2))
    middle = sorted(plans, key=lambda p: p["Execution Time"])[2]["Plan"]
    blocks = middle["Shared Hit Blocks"] + middle["Shared Read Blocks"]
    elapsed = median(p["Execution Time"] for p in plans)
    print(f"{path.stem:26} {elapsed:9.3f} ms {blocks:8d} shared blocks")


if __name__ == "__main__":
    output = Path("data/processed") / f"plans-{uuid4().hex[:8]}"
    output.mkdir(parents=True)
    with create_engine(database_url(), hide_parameters=True).begin() as db:
        db.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for sql_file in sorted(Path("sql/analytics").glob("*.sql")):
            profile(db, sql_file, output)
        if db.exec_driver_sql("SELECT EXISTS (SELECT FROM uci.imports)").scalar():
            profile(db, Path("sql/uk_day.sql"), output)
    print(f"Plans in {output}")
