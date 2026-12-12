"""Snapshot the batch, then parse CSV records without guessing data types."""
import csv
import logging
import shutil
from pathlib import Path

import pandas as pd

from .contract import COLUMNS


def read_csv(path: Path, columns: tuple[str, ...]) -> pd.DataFrame:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            if sorted(header) != sorted(columns):
                raise ValueError(f"{path}: expected columns {columns}, found {header}")
            rows = []
            for number, row in enumerate(reader, start=2):
                if len(row) != len(header):
                    raise ValueError(f"{path}: wrong field count at record {number}")
                if any("\x00" in field for field in row):
                    raise ValueError(f"{path}: null byte at record {number}")
                rows.append(row)
        except (csv.Error, UnicodeError) as exc:
            raise ValueError(f"{path}: invalid CSV near line {reader.line_num}") from exc
    if not rows:
        raise ValueError(f"{path}: no data rows")
    logging.info("Read %d rows from %s", len(rows), path)
    return pd.DataFrame(rows, columns=header)[list(columns)]


def ingest(source: Path, snapshot: Path) -> dict[str, pd.DataFrame]:
    paths = [source / f"{name}.csv" for name in COLUMNS]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing CSV files: {missing}")
    snapshot.mkdir(parents=True, exist_ok=False)
    for path in paths:
        shutil.copyfile(path, snapshot / path.name)
    return {
        table: read_csv(snapshot / f"{table}.csv", fields)
        for table, fields in COLUMNS.items()
    }
