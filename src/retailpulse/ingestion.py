"""Snapshot the batch, then parse CSV records without guessing data types."""

import csv
import hashlib
import logging
import shutil
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from .api import fetch
from .contract import COLUMNS, DELTA_COLUMNS
from .transformation import convert


def records(path: Path, columns: tuple[str, ...]) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        count = 0
        try:
            header = next(reader, [])
            if sorted(header) != sorted(columns):
                raise ValueError(f"{path}: expected columns {columns}, found {header}")
            for count, row in enumerate(reader, start=1):
                if len(row) != len(header):
                    raise ValueError(f"{path}: wrong field count at record {count + 1}")
                if any("\x00" in field for field in row):
                    raise ValueError(f"{path}: null byte at record {count + 1}")
                yield dict(zip(header, row, strict=True))
        except (csv.Error, UnicodeError) as exc:
            raise ValueError(f"{path}: invalid CSV near line {reader.line_num}") from exc
    if not count:
        raise ValueError(f"{path}: no data rows")
    logging.info("Read %d rows from %s", count, path)


def read_csv(path: Path, columns: tuple[str, ...]) -> pd.DataFrame:
    return pd.DataFrame(records(path, columns), columns=columns)


def typed_records(path: Path, fields: tuple[str, ...]) -> Iterator[dict]:
    """Strict streaming mode fails the whole delivery on a bad value."""
    for n, row in enumerate(records(path, fields), start=2):
        converted = {}
        for field, value in row.items():
            try:
                converted[field] = convert(field, value)
            except ValueError as exc:
                raise ValueError(f"{path.name} record {n}, {field}: {exc}") from exc
        yield converted


def snapshot_files(source: Path | str, snapshot: Path, delta: bool) -> dict[str, str]:
    if isinstance(source, str):
        fetch(source, snapshot)
        source = snapshot
    contract = DELTA_COLUMNS if delta else COLUMNS
    files = {p.stem for p in source.glob("*.csv") if p.is_file()}
    if not delta and (missing := COLUMNS.keys() - files):
        raise FileNotFoundError(f"Missing CSV files: {sorted(t + '.csv' for t in missing)}")
    if not files or files - contract.keys():
        raise ValueError(f"Expected supported CSV files, found {sorted(files)}")
    if snapshot != source:
        snapshot.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name in contract:
        if name in files:
            path = snapshot / f"{name}.csv"
            if snapshot != source:
                shutil.copyfile(source / path.name, path)
            with path.open("rb") as stream:
                hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def read_snapshot(snapshot: Path) -> dict[str, pd.DataFrame]:
    return {t: read_csv(snapshot / f"{t}.csv", fields) for t, fields in COLUMNS.items()}
