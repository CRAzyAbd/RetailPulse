"""Read-only comparison of local demo artifacts with the committed examples."""

import argparse
import json
import logging
from pathlib import Path

EXAMPLES = Path("tests/fixtures")
OUTPUT = Path("data/processed")


def latest(pattern: str) -> Path:
    matches = list(OUTPUT.glob(pattern))
    if not matches:
        raise SystemExit("Run scripts/demo.sh first")
    return max(matches, key=lambda path: path.stat().st_mtime_ns)


def verify(expect: str | None = None) -> None:
    report_path = latest("*/report.json")
    report = json.loads(report_path.read_text())
    if report["status"] != "committed":
        raise SystemExit(f"Latest run was not committed: {report_path}")
    scenarios = [expect] if expect else ["first-load", "retry"]
    expected = [
        json.loads((EXAMPLES / f"{scenario}.json").read_text())["tables"] for scenario in scenarios
    ]
    if report["tables"] not in expected:
        raise SystemExit(f"Unexpected demo counts in {report_path}")
    for table in report["tables"]:
        source = Path("data/sample") / f"{table}.csv"
        raw = Path("data/raw") / report["run_id"] / source.name
        if raw.read_bytes() != source.read_bytes():
            raise SystemExit(f"Source and snapshot differ: {source.name}")
    export = latest("analytics-*")
    references = list(EXAMPLES.glob("*.csv"))
    if len(references) != 10:
        raise SystemExit("Expected ten reference CSVs")
    for reference in references:
        actual = export / reference.name
        if actual.read_text() != reference.read_text():
            raise SystemExit(f"Export differs: {actual}")
    logging.info("Verified demo counts, source snapshots and SQL exports in %s", OUTPUT)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect", choices=["first-load", "retry"])
    verify(parser.parse_args().expect)
