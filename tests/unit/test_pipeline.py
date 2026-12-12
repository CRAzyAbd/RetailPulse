import json

import pytest

from retailpulse.pipeline import run
from retailpulse.sample import generate


def test_validation_only(tmp_path):
    source = tmp_path / "source"
    generate(source)
    output = run(source, tmp_path, None)
    report = json.loads((output / "report.json").read_text())
    assert report["status"] == "validated"
    assert sum(t["rejected"] for t in report["tables"].values()) == 11
    assert "unknown product_id" in (output / "order_items_rejected.csv").read_text()
    assert (tmp_path / "raw" / output.name / "orders.csv").read_bytes() == (
        source / "orders.csv"
    ).read_bytes()


def test_failure_report(tmp_path):
    with pytest.raises(FileNotFoundError):
        run(tmp_path, tmp_path, None)
    report = json.loads(next(tmp_path.rglob("report.json")).read_text())
    assert report["status"] == "failed"
    assert "Missing CSV" in report["error"]


def test_database_error_redacts_parameters(tmp_path, monkeypatch):
    from sqlalchemy.exc import OperationalError

    def failed_load(engine, tables, **kwargs):
        raise OperationalError("INSERT", {"email": "private@example.com"}, Exception("secret"))

    monkeypatch.setattr("retailpulse.pipeline.load", failed_load)
    generate(tmp_path)
    with pytest.raises(RuntimeError, match="OperationalError"):
        run(tmp_path, tmp_path, object())
    report = next(tmp_path.rglob("report.json")).read_text()
    assert "private@example.com" not in report
    assert "secret" not in report
    assert json.loads(report)["status"] == "failed"
