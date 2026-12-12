from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from retailpulse.ingestion import read_snapshot, snapshot_files
from retailpulse.sample import generate
from retailpulse.transformation import convert
from retailpulse.validation import check_table, validate


@pytest.mark.parametrize(
    "field,value",
    [
        ("order_date", "2025-02-29"),
        ("order_date", "20240101"),
        ("email", "no-at"),
        ("customer_name", " "),
        ("order_status", "unknown"),
        ("quantity", "0"),
        ("quantity", "-1"),
        ("quantity", "3.5"),
        ("quantity", str(2**31)),
        ("order_id", str(2**63)),
        ("unit_price", "NaN"),
        ("unit_price", "0.001"),
        ("unit_price", "-1"),
        ("unit_price", "1e6"),
    ],
)
def test_invalid(field, value):
    with pytest.raises(ValueError):
        convert(field, value)


def test_normalization():
    assert convert("customer_name", "  A  B ") == "A B"
    assert convert("category", " hOMe ") == "Home"
    assert convert("email", " A@B.COM ") == "a@b.com"
    assert convert("unit_price", "0.10") == Decimal("0.10")
    assert convert("order_date", "2024-02-29") == date(2024, 2, 29)
    assert convert("quantity", "02") == 2


def test_conflicting_ids_reject_both():
    df = pd.DataFrame({"product_id": ["1", "01"], "unit_price": ["2", "3"]})
    table = check_table(df, "product_id")
    assert not table.rows and table.duplicates == 1
    assert table.rejected(df)["record"].tolist() == [2, 3]


def test_batch_reconciliation(tmp_path):
    generate(tmp_path)
    snapshot_files(tmp_path, tmp_path / "raw", delta=False)
    batch = read_snapshot(tmp_path / "raw")
    tables = validate(batch)
    assert [len(t.rows) for t in tables.values()] == [1000, 200, 10000, 29808]
    assert sum(t.duplicates for t in tables.values()) == 2
    for key, table in tables.items():
        assert len(table.rows) + len(table.errors) == len(batch[key])
    reasons = set(tables["orders"].errors.values())
    assert {"unknown customer_id", "order contains invalid lines"} <= reasons
    assert "unknown product_id" in tables["order_items"].errors.values()
    assert batch["customers"].iloc[0]["customer_name"] == " Shopper   1 "
