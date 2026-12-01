"""Tests for mDNS discovery without requiring a real LAN."""
from types import SimpleNamespace

import pytest

from lan_pulse import discovery


def test_discover_server_url_uses_advertised_endpoint(monkeypatch):
    class FakeZeroconf:
        def get_service_info(self, service_type, name, timeout):
            return SimpleNamespace(
                properties={b"path": b"/ws"},
                parsed_addresses=lambda: ["192.168.1.25"],
                port=8765,
            )

        def close(self):
            pass

    class FakeBrowser:
        def __init__(self, zeroconf, service_type, listener):
            listener.add_service(zeroconf, service_type, "LAN Pulse._lan-pulse._tcp.local.")

        def cancel(self):
            pass

    monkeypatch.setattr(discovery, "Zeroconf", FakeZeroconf)
    monkeypatch.setattr(discovery, "ServiceBrowser", FakeBrowser)
    assert discovery.discover_server_url(timeout=0.01) == "ws://192.168.1.25:8765/ws"


def test_discover_server_url_reports_missing_host(monkeypatch):
    class FakeZeroconf:
        def close(self):
            pass

    class FakeBrowser:
        def __init__(self, zeroconf, service_type, listener):
            pass

        def cancel(self):
            pass

    monkeypatch.setattr(discovery, "Zeroconf", FakeZeroconf)
    monkeypatch.setattr(discovery, "ServiceBrowser", FakeBrowser)
    with pytest.raises(RuntimeError, match="No LAN Pulse host was discovered"):
        discovery.discover_server_url(timeout=0.01)
