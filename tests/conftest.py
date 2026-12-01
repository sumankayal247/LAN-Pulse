"""Shared test fixtures."""
import pytest


@pytest.fixture(autouse=True)
def isolate_server_history(monkeypatch, tmp_path):
    monkeypatch.setenv("LAN_PULSE_DB_PATH", str(tmp_path / "history.sqlite3"))
