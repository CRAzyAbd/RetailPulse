"""Coordinate one batch and keep its files separate from earlier runs."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from psycopg import Error as PsycopgError
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from .contract import COLUMNS, DELTA_COLUMNS
from .database import load
from .ingestion import read_snapshot, snapshot_files, typed_records
from .validation import validate


def prepare_snapshot(raw: Path, output: Path, counts: dict) -> dict:
    batch = read_snapshot(raw)
    checked = validate(batch)
    for name, table in checked.items():
        counts[name] = {
            "read": len(batch[name]),
            "valid": len(table.rows),
            "rejected": len(table.errors),
            "duplicates": table.duplicates,
            "loaded": 0,
            "unchanged": 0,
        }
        clean = pd.DataFrame(list(table.rows.values()), columns=COLUMNS[name])
        clean.to_csv(output / f"{name}.csv", index=False)
        table.rejected(batch[name]).to_csv(output / f"{name}_rejected.csv", index=False)
        logging.info("%s checks: %s", name, counts[name])
    if not checked["orders"].rows:
        raise ValueError("No complete orders survived validation")
    return {name: table.rows.values() for name, table in checked.items()}


def run(source: Path | str, data: Path, engine: Engine | None, *, delta: bool = False) -> Path:
    start = datetime.now(timezone.utc)
    run_id = start.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = data / "processed" / run_id
    output.mkdir(parents=True)
    report = {"run_id": run_id, "started": start.isoformat(), "tables": {}, "status": "failed"}
    logging.info("Starting run %s, output %s", run_id, output)
    try:
        raw = data / "raw" / run_id
        report["mode"] = "delta" if delta else "snapshot"
        report["source"] = "api" if isinstance(source, str) else "csv"
        hashes = snapshot_files(source, raw, delta)
        report["file_hashes"] = hashes
        if delta:
            if engine is None:
                raise ValueError("Delta checks require PostgreSQL")
            rows = {t: typed_records(raw / f"{t}.csv", DELTA_COLUMNS[t]) for t in hashes}
        else:
            rows = prepare_snapshot(raw, output, report["tables"])

        if engine is None:
            report["status"] = "validated"
        else:
            sizes, inserted = load(engine, rows, run_id=run_id, hashes=hashes, delta=delta)
            for name, count in inserted.items():
                totals = report["tables"].setdefault(
                    name,
                    {"read": sizes[name], "valid": sizes[name], "rejected": 0, "duplicates": 0},
                )
                totals["loaded"] = count
                totals["unchanged"] = totals["valid"] - count
                logging.info("%s loaded=%d unchanged=%d", name, count, totals["unchanged"])
            report["status"] = "committed"
    except (SQLAlchemyError, PsycopgError) as exc:
        cause = getattr(exc, "orig", exc)
        code = getattr(cause, "sqlstate", None)
        constraint = getattr(getattr(cause, "diag", None), "constraint_name", None)
        message = f"Database {type(exc).__name__} (SQLSTATE {code or 'unavailable'})"
        if constraint:
            message += f" at {constraint}"
        report["error"] = message
        raise RuntimeError(message + ". Check database health, credentials and schema.") from exc
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        report["finished"] = datetime.now(timezone.utc).isoformat()
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        logging.info("Run %s finished: %s", run_id, report["status"])
    return output
