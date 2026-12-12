"""Load UCI Online Retail (Chen, 2015, CC BY 4.0) without mixing GBP and USD."""

import argparse
import hashlib
import io
import logging
from decimal import Decimal
from pathlib import Path
from urllib.request import build_opener
from zipfile import ZipFile

from openpyxl import load_workbook
from sqlalchemy import Engine, create_engine, text

from .api import NoRedirect
from .config import database_url
from .migrations import migrate

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
SHA256 = "f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
ROWS = 541_909
HEADER = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
)


def archive_bytes(path: Path) -> bytes:
    if path.exists():
        payload = path.read_bytes()
    else:
        with build_opener(NoRedirect).open(URL, timeout=90) as response:
            payload = response.read(32 * 1024 * 1024)
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("UCI archive checksum differs from the reviewed release")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(payload)
    return payload


def stream_lines(payload: bytes):
    with ZipFile(io.BytesIO(payload)) as archive:
        workbook = load_workbook(
            io.BytesIO(archive.read("Online Retail.xlsx")), read_only=True, data_only=True
        )
    try:
        rows = workbook.active.iter_rows(values_only=True)
        if next(rows) != HEADER:
            raise ValueError("Unexpected UCI header")
        for number, row in enumerate(rows, 2):
            invoice, sku, name, units, timestamp, price, customer, country = row
            yield (
                number,
                str(invoice),
                str(sku),
                name,
                units,
                timestamp,
                Decimal(str(price)),
                customer,
                country,
            )
    finally:
        workbook.close()


def import_dataset(engine: Engine, path: Path) -> int:
    payload = archive_bytes(path)
    with engine.begin() as conn:
        migrate(conn)
        prior = conn.scalar(
            text("SELECT line_count FROM uci.imports WHERE sha256=:sha"), {"sha": SHA256}
        )
        if prior is None:
            with conn.connection.driver_connection.cursor() as cursor:
                with cursor.copy("COPY uci.invoice_lines FROM STDIN") as stream:
                    for row in stream_lines(payload):
                        stream.write_row(row)
            conn.execute(
                text("INSERT INTO uci.imports(sha256, line_count) VALUES (:sha,:n)"),
                {"sha": SHA256, "n": ROWS},
            )
        total = conn.scalar(text("SELECT SUM(line_count) FROM mart.uk_monthly_activity"))
        if total != ROWS or prior not in (None, ROWS):
            raise ValueError("Unexpected UCI line count")
    return ROWS if prior is None else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/raw/uci/online-retail.zip"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    db = create_engine(database_url(), hide_parameters=True)
    logging.info("UCI lines inserted: %d", import_dataset(db, args.archive))
