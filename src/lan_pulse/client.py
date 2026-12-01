"""Small vendor-neutral WebSocket client for AI agent integrations."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

from websockets.asyncio.client import connect


class AgentClient:
    def __init__(self, url: str, device_id: str, participant_id: str,
                 display_name: str, max_size: int = 20 * 1024) -> None:
        self.url = url
        self.device_id = device_id
        self.participant_id = participant_id
        self.display_name = display_name
        self.max_size = max_size
        self.websocket = None
        self.conversation_id: str | None = None

    async def connect(self):
        self.websocket = await connect(self.url, max_size=self.max_size)
        await self.websocket.send(json.dumps({
            "v": 1, "type": "hello",
            "payload": {"device_id": self.device_id,
                        "participant_id": self.participant_id,
                        "display_name": self.display_name,
                        "client_kind": "agent"},
        }))
        # Consume the connection acknowledgement and initial presence snapshot.
        welcome = json.loads(await self.websocket.recv())
        snapshot = json.loads(await self.websocket.recv())
        history = json.loads(await self.websocket.recv())
        if (welcome.get("type") != "welcome" or
                snapshot.get("type") != "presence_snapshot" or
                history.get("type") != "history_snapshot"):
            await self.close()
            raise RuntimeError("Server returned an invalid handshake")
        self.conversation_id = welcome["payload"]["conversation_id"]
        self.initial_history = history["payload"]["messages"]
        return welcome, snapshot, history

    async def send_text(self, content: str) -> None:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        await self.websocket.send(json.dumps({
            "v": 1, "type": "message",
            "payload": {"message_id": str(uuid4()),
                        "conversation_id": self.conversation_id,
                        "participant_id": self.participant_id,
                        "device_id": self.device_id,
                        "sent_at": datetime.now(UTC).isoformat(),
                        "content": content, "content_type": "text"},
        }))

    async def import_history(self, messages: list[dict]) -> None:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        if not 1 <= len(messages) <= 500:
            raise ValueError("History import must contain between 1 and 500 messages")
        await self.websocket.send(json.dumps({
            "v": 1, "type": "history_import", "payload": {"messages": messages},
        }))

    async def receive(self) -> dict:
        if self.websocket is None:
            raise RuntimeError("AgentClient is not connected")
        return json.loads(await self.websocket.recv())

    async def close(self) -> None:
        if self.websocket is not None:
            await self.websocket.close()
            self.websocket = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.close()
