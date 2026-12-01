"""Local SQLite history storage for the single shared conversation."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any


def default_database_path() -> Path:
    if os.getenv("LAN_PULSE_DB_PATH"):
        return Path(os.environ["LAN_PULSE_DB_PATH"]).expanduser()
    if sys.platform == "win32":
        base = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "lan-pulse" / "history.sqlite3"


class HistoryStore:
    def __init__(self, path: str | Path | None = None, limit: int = 10000) -> None:
        self.path = Path(path) if path is not None else default_database_path()
        self.limit = max(1, limit)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.connection = sqlite3.connect(str(self.path))
        if str(self.path) != ":memory:" and os.name != "nt":
            os.chmod(self.path, 0o600)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id TEXT NOT NULL UNIQUE,
                event_json TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def load_messages(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT event_json FROM messages ORDER BY id DESC LIMIT ?",
            (self.limit,),
        ).fetchall()
        return [json.loads(row[0]) for row in reversed(rows)]

    def save_events(self, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        records = [
            (
                event["payload"]["message_id"],
                json.dumps(event, ensure_ascii=False, separators=(",", ":")),
            )
            for event in events
        ]
        with self.connection:
            self.connection.executemany(
                "INSERT OR IGNORE INTO messages (message_id, event_json) VALUES (?, ?)",
                records,
            )
            self.connection.execute(
                """
                DELETE FROM messages
                WHERE id NOT IN (
                    SELECT id FROM messages ORDER BY id DESC LIMIT ?
                )
                """,
                (self.limit,),
            )

    def close(self) -> None:
        self.connection.close()
