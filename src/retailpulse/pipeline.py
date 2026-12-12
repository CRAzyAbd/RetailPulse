"""Coordinate one batch and keep its files separate from earlier runs."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from .contract import COLUMNS
from .database import load
from .ingestion import ingest
from .validation import validate


def run(source: Path, data: Path, engine: Engine | None) -> Path:
    start = datetime.now(timezone.utc)
    run_id = start.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = data / "processed" / run_id
    output.mkdir(parents=True)
    report = {"run_id": run_id, "started": start.isoformat(), "tables": {}, "status": "failed"}
    logging.info("Starting run %s, output %s", run_id, output)
    try:
        batch = ingest(source, data / "raw" / run_id)
        checked = validate(batch)
        for name, table in checked.items():
            counts = {
                "read": len(batch[name]), "valid": len(table.rows),
                "rejected": len(table.errors), "duplicates": table.duplicates,
                "loaded": 0, "unchanged": 0,
            }
            report["tables"][name] = counts
            clean = pd.DataFrame(list(table.rows.values()), columns=COLUMNS[name])
            clean.to_csv(output / f"{name}.csv", index=False)
            table.rejected(batch[name]).to_csv(output / f"{name}_rejected.csv", index=False)
            logging.info("%s checks: %s", name, counts)
        if not checked["orders"].rows:
            raise ValueError("No complete orders survived validation")
        if engine is None:
            report["status"] = "validated"
        else:
            inserted = load(engine, checked)
            for name, count in inserted.items():
                totals = report["tables"][name]
                totals["loaded"] = count
                totals["unchanged"] = totals["valid"] - count
                logging.info("%s loaded=%d unchanged=%d", name, count, totals["unchanged"])
            report["status"] = "committed"
    except SQLAlchemyError as exc:
        # PostgreSQL exceptions can contain source data. Keep diagnostics bounded.
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        message = f"Database {type(exc).__name__} (SQLSTATE {code or 'unavailable'})"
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
