import csv
import json
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text

from retailpulse.analytics import export
from retailpulse.migrations import migrate
from retailpulse.pipeline import run
from retailpulse.sample import generate


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_sample_end_to_end(tmp_path, engine):
    source = tmp_path / "source"
    generate(source)
    first = run(source, tmp_path, engine)
    retry = run(source, tmp_path, engine)
    for folder, inserts in [(first, 41008), (retry, 0)]:
        report = json.loads((folder / "report.json").read_text())
        assert report["status"] == "committed"
        counts = report["tables"].values()
        assert sum(t["loaded"] for t in counts) == inserts
        assert sum(t["rejected"] for t in counts) == 11
        assert all(t["valid"] == t["loaded"] + t["unchanged"] for t in counts)

    completed = {
        o["order_id"] for o in read_rows(first / "orders.csv") if o["order_status"] == "completed"
    }
    total = sum(
        Decimal(r["unit_price"]) * int(r["quantity"])
        for r in read_rows(first / "order_items.csv")
        if r["order_id"] in completed
    )
    assert len(completed) == 9500
    assert total == Decimal("3451974.87")
    results = tmp_path / "sql"
    export(engine, results)
    paths = sorted(results.glob("*.csv"))
    assert len(paths) == 10
    for path in paths:
        assert read_rows(path) == read_rows(Path("tests/fixtures") / path.name)
    for index in (1, 7, 9):
        assert sum(Decimal(r["revenue"]) for r in read_rows(paths[index])) == total
    assert sum(int(r["purchases"]) for r in read_rows(paths[8])) == len(completed)

    # Simulate a late correction using a separate copy of the input.
    changed = tmp_path / "changed"
    generate(changed)
    products = changed / "products.csv"
    products.write_text(products.read_text().replace("Lamp 1,", "Updated lamp,", 1))
    with pytest.raises(ValueError, match="Conflicting products"):
        run(changed, tmp_path, engine)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT product_name FROM products WHERE product_id=1")) == "Lamp 1"


def test_trend_handles_gaps_and_zero(engine, tmp_path):
    with engine.begin() as conn:
        migrate(conn)
        conn.exec_driver_sql("""
            INSERT INTO customers(customer_id,customer_name,email,created_at) VALUES (1, 'A', 'a@example.com', '2024-01-01');
            INSERT INTO products(product_id,product_name,category,unit_price) VALUES (1, 'Cup', 'Home', 50);
            INSERT INTO orders(order_id,customer_id,order_date,order_status) VALUES
                (1, 1, '2024-01-01', 'completed'),
                (2, 1, '2024-02-01', 'cancelled'),
                (3, 1, '2024-03-01', 'completed');
            INSERT INTO order_items(order_item_id,order_id,product_id,quantity,unit_price) VALUES
                (1, 1, 1, 1, 10), (2, 2, 1, 1, 50), (3, 3, 1, 1, 5);
        """)
    export(engine, tmp_path / "results")
    rows = read_rows(tmp_path / "results/10_revenue_trends.csv")
    assert [Decimal(r["revenue"]) for r in rows] == [10, 0, 5]
    assert [r["growth_pct"] for r in rows] == ["", "-100.00", ""]
