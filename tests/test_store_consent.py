"""Consent must survive restarts (stored in SQLite). Uses a temp DB — no Claude."""
from src.core import config, store


def test_consent_is_saved_and_read(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    assert not store.has_consent(42)
    store.save_consent(42)
    store.save_consent(42)  # agreeing twice is fine
    assert store.has_consent(42)
    assert not store.has_consent(7)
