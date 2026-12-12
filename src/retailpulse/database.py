"""Stream typed rows through PostgreSQL COPY and compare immutable business keys."""

import json
from collections.abc import Iterable
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Connection, Engine, text

from .contract import DELTA_COLUMNS
from .migrations import migrate
from .quality import assert_quality


def stage(conn: Connection, name: str, rows: Iterable[dict]) -> int:
    # All identifiers come from the fixed contract. Values travel over COPY.
    fields = DELTA_COLUMNS[name]
    columns = ", ".join(fields)
    conn.exec_driver_sql(
        f"CREATE TEMP TABLE stage_{name} ON COMMIT DROP AS "
        f"SELECT {columns} FROM {name} WITH NO DATA"
    )
    total = 0
    with conn.connection.driver_connection.cursor() as cursor:
        with cursor.copy(f"COPY stage_{name} ({columns}) FROM STDIN") as stream:
            for total, row in enumerate(rows, start=1):
                stream.write_row(tuple(row[field] for field in fields))
    if total:
        duplicate = conn.exec_driver_sql(
            f"SELECT {fields[0]} FROM stage_{name} GROUP BY 1 HAVING count(*) > 1 LIMIT 1"
        ).scalar()
        if duplicate is not None:
            raise ValueError(f"Duplicate {fields[0]}={duplicate} in {name}")
        conn.exec_driver_sql(f"CREATE UNIQUE INDEX ON stage_{name} ({fields[0]})")
        conn.exec_driver_sql(f"ANALYZE stage_{name}")
    return total


def append_rows(conn: Connection, name: str, run_id: str) -> int:
    fields = DELTA_COLUMNS[name]
    key = fields[0]
    columns = ", ".join(fields)
    changed = " OR ".join(f"s.{c} IS DISTINCT FROM t.{c}" for c in fields[1:])
    conflict = conn.exec_driver_sql(
        f"SELECT s.{key} FROM stage_{name} s JOIN {name} t USING ({key}) WHERE {changed} LIMIT 1"
    ).scalar()
    if conflict is not None:
        raise ValueError(f"Conflicting {name} record for {key}={conflict}")
    result = conn.execute(
        text(f"""
        INSERT INTO {name} ({columns}, source_run)
        SELECT {columns}, :run_id FROM stage_{name} s
        WHERE NOT EXISTS (SELECT FROM {name} t WHERE t.{key} = s.{key})
    """),
        {"run_id": run_id},
    )
    return result.rowcount


def load(
    engine: Engine,
    rows: dict[str, Iterable[dict]],
    *,
    run_id: str | None = None,
    hashes: dict | None = None,
    delta: bool = False,
) -> tuple[dict, dict]:
    run_id = run_id or uuid4().hex
    with engine.begin() as conn:
        migrate(conn)
        conn.execute(
            text("""
            INSERT INTO batch_runs(run_id, mode, file_hashes)
            VALUES (:id, :mode, CAST(:hashes AS jsonb))
        """),
            {
                "id": run_id,
                "mode": "delta" if delta else "snapshot",
                "hashes": json.dumps(hashes or {}),
            },
        )
        totals = {}
        for name in DELTA_COLUMNS:
            count = stage(conn, name, rows.get(name, ()))
            if name in rows:
                totals[name] = count
        if "orders" in rows or "order_items" in rows:
            invalid = conn.exec_driver_sql(Path("sql/check_orders.sql").read_text()).scalar()
            if invalid is not None:
                raise ValueError(f"Changed line set or incomplete order_id={invalid}")
        inserted = {name: append_rows(conn, name, run_id) for name in totals}
        if "order_status_events" in rows or "refunds" in rows:
            problem = conn.exec_driver_sql(Path("sql/check_history.sql").read_text()).first()
            if problem:
                raise ValueError(f"order_id={problem.order_id}: {problem.reason}")
        assert_quality(conn)
        conn.execute(
            text("""
            UPDATE batch_runs SET inserted = CAST(:counts AS jsonb) WHERE run_id = :id
        """),
            {"counts": json.dumps(inserted), "id": run_id},
        )
    return totals, inserted
