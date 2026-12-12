import pytest

from retailpulse.config import database_url


def test_missing_password(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    with pytest.raises(ValueError, match="POSTGRES_PASSWORD"):
        database_url()


def test_special_characters(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "test:@/?")
    url = database_url()
    assert url.password == "test:@/?"
    assert url.password not in str(url)
