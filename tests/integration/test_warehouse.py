from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from retailpulse.migrations import migrate
from retailpulse.pipeline import run
from retailpulse.quality import assert_quality


def test_permissions_history_and_reconciliation(engine, tmp_path):
    with engine.begin() as conn:
        migrate(conn)
        for _ in range(2):
            conn.exec_driver_sql(Path("sql/roles.sql").read_text())
    loader = create_engine(engine.url, connect_args={"options": "-c role=retailpulse_loader"})
    try:
        source = tmp_path / "base"
        source.mkdir()
        for table, rows in {
            "customers": "customer_id,customer_name,email,created_at\n1,Customer,a@example.com,2024-01-01",
            "products": "product_id,product_name,category,unit_price\n1,Lamp,Home,25.00",
            "orders": "order_id,customer_id,order_date,order_status\n1,1,2024-01-01,completed\n2,1,2024-02-01,completed\n3,1,2024-03-01,completed",
            "order_items": "order_item_id,order_id,product_id,quantity,unit_price\n1,1,1,1,20\n2,2,1,1,21\n3,3,1,1,22",
        }.items():
            (source / f"{table}.csv").write_text(rows)
        run(source, tmp_path, loader)
        for number, day, category in [(10, "2024-03-01", "Office"), (11, "2024-02-01", "Lighting")]:
            feed = tmp_path / str(number)
            feed.mkdir()
            (feed / "product_changes.csv").write_text(
                "change_id,product_id,effective_date,product_name,category,unit_price\n"
                f"{number},1,{day},Lamp,{category},28.00\n"
            )
            run(feed, tmp_path, loader, delta=True)
            run(feed, tmp_path, loader, delta=True)
        with loader.connect() as conn, pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text("DELETE FROM products"))
    finally:
        loader.dispose()

    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM warehouse.dim_product")) == 3
        assert conn.scalar(text("SELECT sum(net_revenue) FROM mart.monthly_sales")) == 63
        conn.execute(text("SET LOCAL ROLE retailpulse_reader"))
        assert dict(
            conn.execute(text("SELECT category,net_revenue FROM mart.category_sales")).all()
        ) == {"Home": 20, "Lighting": 21, "Office": 22}
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text("SELECT email FROM customers"))
    with engine.connect() as conn:
        conn.execute(
            text(
                "INSERT INTO orders(order_id,customer_id,order_date,order_status) VALUES(4,1,current_date,'completed')"
            )
        )
        with pytest.raises(ValueError, match="empty_order"):
            assert_quality(conn)
