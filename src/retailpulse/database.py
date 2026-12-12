"""Append immutable records in one PostgreSQL transaction."""
from pathlib import Path

from sqlalchemy import Connection, Engine, MetaData, Table, select, text

from .contract import COLUMNS
from .validation import CheckedTable


def batches(rows: list, size: int = 1000):
    for start in range(0, len(rows), size):
        yield rows[start:start + size]


def append_rows(conn: Connection, table: Table, records: list[dict]) -> int:
    key = COLUMNS[table.name][0]
    inserted = 0
    for group in batches(records):
        ids = [r[key] for r in group]
        query = select(table).where(table.c[key].in_(ids))
        existing = {r[key]: dict(r) for r in conn.execute(query).mappings()}
        new = []
        for row in group:
            if row[key] not in existing:
                new.append(row)
            elif existing[row[key]] != row:
                raise ValueError(f"Conflicting {table.name} record for {key}={row[key]}")
        if new:
            conn.execute(table.insert(), new)
            inserted += len(new)
    return inserted


def check_line_sets(conn: Connection, items: Table, records: list[dict]) -> None:
    """A rerun must not silently add or omit lines on a saved order."""
    incoming = {}
    for row in records:
        incoming.setdefault(row["order_id"], set()).add(row["order_item_id"])
    for group in batches(list(incoming)):
        query = select(items.c.order_id, items.c.order_item_id).where(
            items.c.order_id.in_(group)
        )
        stored = {}
        for order_id, line_id in conn.execute(query):
            stored.setdefault(order_id, set()).add(line_id)
        for order_id, lines in stored.items():
            if lines != incoming[order_id]:
                raise ValueError(f"Changed line set for order_id={order_id}")


def load(engine: Engine, tables: dict[str, CheckedTable]) -> dict[str, int]:
    counts = {}
    with engine.begin() as conn:
        # Serialize RetailPulse writers until commit, including first-time setup.
        conn.execute(text("SELECT pg_advisory_xact_lock(748321)"))
        conn.exec_driver_sql(Path("sql/schema.sql").read_text(encoding="utf-8"))
        metadata = MetaData()
        for name in COLUMNS:
            table = Table(name, metadata, autoload_with=conn)
            records = list(tables[name].rows.values())
            if name == "order_items":
                check_line_sets(conn, table, records)
            counts[name] = append_rows(conn, table, records)
    return counts
