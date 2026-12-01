"""Derive a stable, app-scoped ID from the current OS installation identifier.

This identifier is for continuity and display, not authentication. Never expose the
underlying OS identifier. Android clients use the Android secure ID through the platform settings command.
The adapter intentionally fails closed rather than substituting a mutable IP or MAC address.
"""
from __future__ import annotations

import hashlib
import os
import platform
import subprocess
from pathlib import Path

_NAMESPACE = b"lan-pulse:device-id:v1:"
_MACHINE_ID_PATHS = (Path("/etc/machine-id"), Path("/var/lib/dbus/machine-id"))


def _read_linux_machine_id() -> str:
    for path in _MACHINE_ID_PATHS:
        try:
            value = path.read_text(encoding="ascii").strip().lower()
        except (OSError, UnicodeError):
            continue
        if value:
            return value
    raise RuntimeError("Linux machine-id is unavailable")


def _read_windows_machine_guid() -> str:
    import winreg

    key_path = r"SOFTWARE\Microsoft\Cryptography"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
        value, _ = winreg.QueryValueEx(key, "MachineGuid")
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError("Windows MachineGuid is unavailable")
    return value.strip().lower()


def get_os_installation_identifier() -> str:
    system = platform.system().lower()
    if "ANDROID_ROOT" in os.environ or "ANDROID_DATA" in os.environ:
        result = subprocess.run(
            ["settings", "get", "secure", "android_id"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        value = result.stdout.strip().lower()
        if not value or value in {"null", "0"}:
            raise RuntimeError("Android secure installation identifier is unavailable")
        return value
    if system == "linux":
        return _read_linux_machine_id()
    if system == "windows":
        return _read_windows_machine_guid()
    raise RuntimeError(f"Unsupported operating system for device identity: {system}")


def derive_device_id(os_identifier: str) -> str:
    normalized = os_identifier.strip().lower()
    if not normalized:
        raise ValueError("OS installation identifier cannot be empty")
    digest = hashlib.sha256(_NAMESPACE + normalized.encode("utf-8")).hexdigest()
    return f"dev_{digest[:32]}"


def get_device_id() -> str:
    return derive_device_id(get_os_installation_identifier())
