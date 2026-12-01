"""Shared test fixtures."""
import pytest


@pytest.fixture(autouse=True)
def isolate_server_history(monkeypatch):
    monkeypatch.setenv("LAN_PULSE_DB_PATH", ":memory:")
