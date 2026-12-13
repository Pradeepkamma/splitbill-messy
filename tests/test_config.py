"""Settings read from the environment."""

from app import config


def test_database_path_defaults_to_local_file(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    assert config.database_path() == "splitbill.db"


def test_database_path_follows_splitbill_db(monkeypatch, tmp_path):
    target = str(tmp_path / "trip.db")
    monkeypatch.setenv("SPLITBILL_DB", target)
    assert config.database_path() == target


def test_currency_label_defaults_to_rs(monkeypatch):
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert config.currency_label() == "Rs"


def test_currency_label_follows_splitbill_currency(monkeypatch):
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert config.currency_label() == "INR"
