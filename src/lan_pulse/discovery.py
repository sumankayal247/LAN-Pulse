"""Zero-configuration LAN Pulse host discovery over multicast DNS."""
from __future__ import annotations

import threading

from zeroconf import ServiceBrowser, ServiceListener, Zeroconf

SERVICE_TYPE = "_lan-pulse._tcp.local."


def discover_server_url(timeout: float = 3.0) -> str:
    """Find a LAN Pulse server advertising its WebSocket endpoint on the LAN."""
    found: list[str] = []
    ready = threading.Event()
    zeroconf = Zeroconf()

    class Listener(ServiceListener):
        def add_service(self, zc: Zeroconf, service_type: str, name: str) -> None:
            info = zc.get_service_info(service_type, name, timeout=1000)
            if info is None or not info.parsed_addresses():
                return
            properties = info.properties or {}
            path = properties.get(b"path", b"/ws").decode("utf-8", errors="replace")
            if not path.startswith("/") or ".." in path.split("/"):
                return
            addresses = info.parsed_addresses()
            address = next((item for item in addresses if ":" not in item), addresses[0])
            if ":" in address:
                address = f"[{address}]"
            scheme = "wss" if properties.get(b"tls") == b"true" else "ws"
            found.append(f"{scheme}://{address}:{info.port}{path}")
            ready.set()

        def update_service(self, zc: Zeroconf, service_type: str, name: str) -> None:
            self.add_service(zc, service_type, name)

        def remove_service(self, zc: Zeroconf, service_type: str, name: str) -> None:
            return

    browser = ServiceBrowser(zeroconf, SERVICE_TYPE, Listener())
    try:
        ready.wait(timeout)
    finally:
        browser.cancel()
        zeroconf.close()
    if not found:
        raise RuntimeError(
            "No LAN Pulse host was discovered. Set LAN_PULSE_URL or start the server "
            "with --host 0.0.0.0 on the same LAN."
        )
    return found[0]
