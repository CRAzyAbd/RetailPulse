import json
from pathlib import Path

import pytest
from sqlalchemy import text

from retailpulse.contract import DELTA_COLUMNS
from retailpulse.migrations import migrate
from retailpulse.pipeline import run


def delivery(folder, **feeds):
    folder.mkdir()
    for name, values in feeds.items():
        header = ",".join(DELTA_COLUMNS[name])
        (folder / f"{name}.csv").write_text(f"{header}\n{values}\n")
    return folder


def test_upgrade_replay_and_late_events(tmp_path, engine):
    with engine.begin() as conn:
        conn.exec_driver_sql(Path("sql/migrations/001_retail.sql").read_text())
        conn.exec_driver_sql("""
            INSERT INTO customers VALUES (1, 'A', 'a@example.com', '2024-01-01');
            INSERT INTO products VALUES (1, 'Cup', 'Home', 50);
        """)
        migrate(conn)
        migrate(conn)
        assert conn.scalar(text("SELECT count(*) FROM schema_migrations")) == 5
        assert conn.scalar(text("SELECT product_name FROM products")) == "Cup"

    def submit(name, **feeds):
        output = run(delivery(tmp_path / name, **feeds), tmp_path, engine, delta=True)
        return json.loads((output / "report.json").read_text())

    order = submit("sale", orders="1,1,2024-01-03,completed", order_items="1,1,1,3,12.50")
    submit("cancel", order_status_events="20,1,2024-01-04,cancelled")
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT order_status FROM current_orders")) == "cancelled"
    with pytest.raises(ValueError, match="outside completed"):
        submit("premature", refunds="1,1,2024-01-04,1")
    submit("restore", order_status_events="21,1,2024-01-05,completed")
    first = submit("partial", refunds="1,1,2024-01-08,1")
    retry = submit("retry", refunds="1,1,2024-01-08,1")
    assert first["file_hashes"] == retry["file_hashes"]
    assert retry["tables"]["refunds"]["unchanged"] == 1

    with pytest.raises(ValueError, match="exceeds sold"):
        submit("over", refunds="2,1,2024-01-09,3")
    with pytest.raises(ValueError, match="outside completed"):
        submit("backdated", order_status_events="22,1,2024-01-07,cancelled")
    with pytest.raises(ValueError, match="before order"):
        submit("early", order_status_events="23,1,2023-12-31,cancelled")
    with pytest.raises(ValueError, match="Conflicting refunds"):
        submit("rewrite", refunds="1,1,2024-01-08,2")
    with pytest.raises(ValueError, match="Duplicate refund_id"):
        submit("duplicate", refunds="2,1,2024-01-08,1\n2,1,2024-01-08,1")
    with pytest.raises(ValueError, match="record 2, quantity"):
        submit("invalid", refunds="2,1,2024-01-08,-2")
    with pytest.raises(RuntimeError, match="refunds_order_item_id_fkey"):
        submit("orphan", refunds="2,404,2024-01-08,1")

    revenue = Path("sql/analytics/01_total_revenue.sql").read_text()
    with engine.connect() as conn:
        assert conn.scalar(text(revenue)) == 25
        assert conn.scalar(text("SELECT count(*) FROM order_history")) == 3
        assert conn.scalar(text("SELECT count(*) FROM batch_runs")) == 5
        assert conn.scalar(text("SELECT source_run FROM orders")) == order["run_id"]
        assert conn.scalar(text("SELECT source_run FROM refunds")) == first["run_id"]
        assert conn.scalar(text("SELECT count(*) FROM refunds")) == 1


def test_migration_checksum(tmp_path, engine):
    script = tmp_path / "001.sql"
    script.write_text("CREATE TABLE test_version(id int)")
    with engine.begin() as conn:
        migrate(conn, tmp_path)
    script.write_text("SELECT 1")
    with pytest.raises(ValueError, match="Applied migration changed"), engine.begin() as conn:
        migrate(conn, tmp_path)
