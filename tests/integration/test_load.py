from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from retailpulse.database import load
from retailpulse.validation import CheckedTable


def test_load_and_rollback(engine):
    tables = {
        "customers": CheckedTable(
            {
                2: dict(
                    customer_id=1,
                    customer_name="A",
                    email="a@example.com",
                    created_at=date(2024, 1, 1),
                )
            }
        ),
        "products": CheckedTable(
            {2: dict(product_id=1, product_name="B", category="Home", unit_price=Decimal("3.25"))}
        ),
        "orders": CheckedTable(
            {
                2: dict(
                    order_id=1, customer_id=1, order_date=date(2024, 2, 1), order_status="completed"
                )
            }
        ),
        "order_items": CheckedTable(
            {
                2: dict(
                    order_item_id=1,
                    order_id=1,
                    product_id=1,
                    quantity=2,
                    unit_price=Decimal("3.10"),
                )
            }
        ),
    }

    def write():
        return load(engine, {t: data.rows.values() for t, data in tables.items()})[1]

    assert sum(write().values()) == 4
    assert sum(write().values()) == 0
    customers = tables["customers"].rows
    customers[3] = dict(customers[2], customer_id=2)
    items = tables["order_items"].rows
    items[3] = dict(items[2], order_item_id=2)
    with pytest.raises(ValueError, match="Changed line set"):
        write()
    del items[3]
    items[2]["quantity"] = 3
    with pytest.raises(ValueError, match="Conflicting"):
        write()
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM customers")) == 1
        assert conn.scalar(text("SELECT quantity FROM order_items")) == 2
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text("UPDATE order_items SET quantity = 0"))
