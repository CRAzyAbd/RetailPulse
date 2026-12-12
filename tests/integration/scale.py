"""Opt-in PostgreSQL workload. Run with pytest -s tests/integration/scale.py."""

import json
import resource
import sys
import time
from pathlib import Path

from retailpulse.pipeline import run


def test_million_lines(engine, tmp_path):
    feed = tmp_path / "feed"
    feed.mkdir()
    (feed / "customers.csv").write_text(
        "customer_id,customer_name,email,created_at\n1,A,a@example.com,2024-01-01\n"
    )
    (feed / "products.csv").write_text(
        "product_id,product_name,category,unit_price\n1,A,Office,1.25\n"
    )
    with (feed / "orders.csv").open("w") as stream:
        stream.write("order_id,customer_id,order_date,order_status\n")
        for order in range(1, 100_001):
            stream.write(f"{order},1,2024-02-01,completed\n")
    with (feed / "order_items.csv").open("w") as stream:
        stream.write("order_item_id,order_id,product_id,quantity,unit_price\n")
        for line in range(1_000_000):
            stream.write(f"{line + 1},{line // 10 + 1},1,1,1.25\n")

    revenue = Path("sql/analytics/01_total_revenue.sql").read_text()
    for expected in (1_100_002, 0):
        start = time.monotonic()
        output = run(feed, tmp_path, engine, delta=True)
        seconds = time.monotonic() - start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        mib = peak / (1024**2 if sys.platform == "darwin" else 1024)
        print(f"Inserted {expected:,} rows in {seconds:.2f}s, process peak {mib:.1f} MiB")
        report = json.loads((output / "report.json").read_text())
        assert sum(t["loaded"] for t in report["tables"].values()) == expected
        with engine.connect() as conn:
            assert conn.exec_driver_sql(revenue).scalar() == 1_250_000
