"""Small vendor-neutral WebSocket client for AI agent integrations."""
from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from uuid import uuid4

from websockets.asyncio.client import connect

from .discovery import discover_server_url


class AgentClient:
    def __init__(self, url: str | None, device_id: str, participant_id: str,
                 display_name: str, max_size: int = 20 * 1024) -> None:
        self.url = url
        self.auto_discover = url is None
        self.auth_token = os.getenv("LAN_PULSE_TOKEN")
        self.device_id = device_id
        self.participant_id = participant_id
        self.display_name = display_name
        self.max_size = max_size
        self.websocket = None
        self.conversation_id: str | None = None
        self.pending_events: list[dict] = []
        self.initial_history: list[dict] = []
        self.initial_presence: list[dict] = []

    async def connect(self):
        if self.auto_discover:
            try:
                self.url = discover_server_url()
            except RuntimeError:
                self.url = "ws://127.0.0.1:8765/ws"
        self.websocket = await connect(self.url, max_size=self.max_size)
        await self.websocket.send(json.dumps({
            "v": 1, "type": "hello",
            "payload": {"device_id": self.device_id,
                        "participant_id": self.participant_id,
                        "display_name": self.display_name,
                        "client_kind": "agent", "auth_token": self.auth_token},
        }, ensure_ascii=False))
        # Consume the connection acknowledgement and initial presence snapshot.
        welcome = None
        snapshot = None
        while welcome is None or snapshot is None:
            event = json.loads(await self.websocket.recv())
            if event.get("type") == "welcome":
                welcome = event
            elif event.get("type") == "presence_snapshot":
                snapshot = event
            else:
                self.pending_events.append(event)
        self.conversation_id = welcome["payload"]["conversation_id"]
        self.initial_presence = snapshot["payload"]["participants"]
        history = None
        while history is None:
            event = json.loads(await self.websocket.recv())
            if event.get("type") == "history_snapshot":
                history = event
            else:
                self.pending_events.append(event)
        history_messages = []
        received_batches = 0
        while received_batches < history["payload"]["batch_count"]:
            event = json.loads(await self.websocket.recv())
            if event.get("type") == "history_batch":
                history_messages.extend(event["payload"]["messages"])
                received_batches += 1
            else:
                self.pending_events.append(event)
        history["payload"]["messages"] = history_messages
        self.initial_history = history_messages
        return welcome, snapshot, history

    async def send_text(self, content: str) -> str:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        if not content or len(content.encode("utf-8")) > 8 * 1024:
            raise ValueError("Message must be non-empty and no larger than 8 KiB UTF-8")
        if any(ord(char) < 32 and char not in "\n\r\t" for char in content):
            raise ValueError("Message contains unsupported control characters")
        message_id = str(uuid4())
        await self.websocket.send(json.dumps({
            "v": 1, "type": "message",
            "payload": {"message_id": message_id,
                        "conversation_id": self.conversation_id,
                        "participant_id": self.participant_id,
                        "device_id": self.device_id,
                        "sent_at": datetime.now(UTC).isoformat(),
                        "content": content, "content_type": "text"},
        }, ensure_ascii=False))
        return message_id

    async def import_history(self, messages: list[dict]) -> None:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        if not messages:
            raise ValueError("History import cannot be empty")
        batch = []
        for message in messages:
            if len(message.get("content", "").encode("utf-8")) > 8 * 1024:
                raise ValueError("Message content exceeds the 8 KiB UTF-8 limit")
            candidate = batch + [message]
            frame = json.dumps({
                "v": 1, "type": "history_import", "payload": {"messages": candidate},
            }, ensure_ascii=False)
            if batch and (len(frame.encode("utf-8")) > 12 * 1024 or len(candidate) > 500):
                await self.websocket.send(json.dumps({
                    "v": 1, "type": "history_import", "payload": {"messages": batch},
                }, ensure_ascii=False))
                batch = [message]
            else:
                batch = candidate
            if len(batch) > 500:
                raise ValueError("History import batch exceeds 500 messages")
        if batch:
            frame = json.dumps({
                "v": 1, "type": "history_import", "payload": {"messages": batch},
            }, ensure_ascii=False)
            if len(frame.encode("utf-8")) > 12 * 1024:
                raise ValueError("A history message exceeds the safe frame size")
            await self.websocket.send(frame)

    async def receive(self) -> dict:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        if self.pending_events:
            return self.pending_events.pop(0)
        return json.loads(await self.websocket.recv())

    async def close(self) -> None:
        websocket = self.websocket
        self.websocket = None
        if websocket is not None:
            await websocket.close()

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.close()
