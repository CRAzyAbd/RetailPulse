import hashlib
import io
from datetime import datetime
from decimal import Decimal
from zipfile import ZipFile

import pytest
from openpyxl import Workbook
from sqlalchemy import text

from retailpulse import uci


def test_native_uk_import_and_replay(tmp_path, engine, monkeypatch):
    sheet = Workbook()
    sheet.active.append(uci.HEADER)
    day = datetime(2011, 11, 1)
    sheet.active.append([101, 25, "Cup", 3, day, 1.123, None, "United Kingdom"])
    sheet.active.append(["C102", 25, "Cup", -1, day, 1.123, 4, "United Kingdom"])
    buf = io.BytesIO()
    sheet.save(buf)
    path = tmp_path / "test.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("Online Retail.xlsx", buf.getvalue())
    with pytest.raises(ValueError, match="checksum"):
        uci.archive_bytes(path)
    monkeypatch.setattr(uci, "SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="line count"):
        uci.import_dataset(engine, path)
    monkeypatch.setattr(uci, "ROWS", 2)
    assert uci.import_dataset(engine, path) == 2
    assert uci.import_dataset(engine, path) == 0
    with engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM mart.uk_monthly_activity")).one()
        assert row.signed_value_gbp == Decimal("2.246")
        assert row.anonymous_lines == row.cancellation_lines == 1
        assert conn.scalar(text("SELECT count(*) FROM warehouse.fact_sales")) == 0
