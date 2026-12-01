"""In-memory single-conversation connection manager."""
from __future__ import annotations

import asyncio
import json
from collections import deque
from time import monotonic
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import WebSocket

from .storage import HistoryStore
from starlette.websockets import WebSocketDisconnect


DEFAULT_CONVERSATION_ID = str(uuid5(NAMESPACE_URL, "lan-pulse:single-conversation:v1"))
MESSAGE_RATE_LIMIT = 30
MESSAGE_RATE_WINDOW_SECONDS = 10


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class Peer:
    websocket: WebSocket
    connection_id: str
    device_id: str
    participant_id: str
    display_name: str
    client_kind: str
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    message_timestamps: deque[float] = field(default_factory=deque)


class Hub:
    def __init__(self) -> None:
        self.conversation_id = DEFAULT_CONVERSATION_ID
        self.peers: dict[str, Peer] = {}
        self.messages: list[dict] = []
        self.sequence = 0
        self.lock = asyncio.Lock()
        self.publish_lock = asyncio.Lock()
        self.message_ids: set[str] = set()
        self.storage: HistoryStore | None = None

    def restore_messages(self, events: list[dict]) -> None:
        self.messages = events[-10000:]
        self.message_ids = {event["payload"]["message_id"] for event in self.messages}
        self.sequence = max(
            (event["payload"].get("sequence", 0) or 0 for event in self.messages),
            default=0,
        )

    async def connect(self, websocket: WebSocket, identity: dict) -> Peer:
        peer = Peer(websocket=websocket, connection_id=str(uuid4()), **identity)
        await peer.send_lock.acquire()
        try:
            async with self.lock:
                snapshot = list(self.peers.values())
                history = list(self.messages)
                self.peers[peer.connection_id] = peer
            await websocket.send_json({
                "v": 1, "type": "welcome",
                "payload": {"connection_id": peer.connection_id,
                            "conversation_id": self.conversation_id,
                            "server_time": utc_now(), "protocol_version": 1},
            })
            await websocket.send_json({
                "v": 1, "type": "presence_snapshot",
                "payload": {"participants": [self.public_peer(item) for item in snapshot]},
            })
            batches = self._split_history_batches(history)
            await websocket.send_json({
                "v": 1, "type": "history_snapshot",
                "payload": {"conversation_id": self.conversation_id,
                            "total_messages": len(history), "batch_count": len(batches)},
            })
            for index, batch in enumerate(batches):
                await websocket.send_json({
                    "v": 1, "type": "history_batch",
                    "payload": {"batch_index": index, "messages": batch},
                })
        except (WebSocketDisconnect, RuntimeError, OSError):
            async with self.lock:
                self.peers.pop(peer.connection_id, None)
            raise
        finally:
            peer.send_lock.release()
        await self.broadcast({
            "v": 1, "type": "presence_joined",
            "payload": self.public_peer(peer),
        }, exclude=peer.connection_id)
        return peer

    @staticmethod
    def public_peer(peer: Peer) -> dict:
        return {"connection_id": peer.connection_id, "device_id": peer.device_id,
                "participant_id": peer.participant_id, "display_name": peer.display_name,
                "client_kind": peer.client_kind}

    async def disconnect(self, peer: Peer) -> None:
        async with self.lock:
            self.peers.pop(peer.connection_id, None)
        await self.broadcast({
            "v": 1, "type": "presence_left",
            "payload": self.public_peer(peer),
        })

    async def publish_message(self, peer: Peer, payload: dict) -> dict:
        async with self.publish_lock:
            message_id = str(payload["message_id"])
            if message_id in self.message_ids:
                raise ValueError("Duplicate message ID")
            now = monotonic()
            while (
                peer.message_timestamps
                and now - peer.message_timestamps[0] >= MESSAGE_RATE_WINDOW_SECONDS
            ):
                peer.message_timestamps.popleft()
            if len(peer.message_timestamps) >= MESSAGE_RATE_LIMIT:
                raise ValueError("Message rate limit exceeded (30 messages per 10 seconds)")
            peer.message_timestamps.append(now)
            async with self.lock:
                self.sequence += 1
                event = {"v": 1, "type": "message",
                         "payload": {**payload, "sender_name": peer.display_name,
                                     "sequence": self.sequence, "received_at": utc_now()}}
                if self.storage is not None:
                    self.storage.save_events([event])
                self.messages.append(event)
                self.message_ids.add(message_id)
                if len(self.messages) > 10000:
                    removed = self.messages.pop(0)
                    self.message_ids.discard(removed["payload"]["message_id"])
            await self.broadcast(event)
            return event

    async def import_history(self, messages: list[dict]) -> list[dict]:
        imported = []
        async with self.publish_lock:
            async with self.lock:
                for payload in messages:
                    message_id = str(payload["message_id"])
                    if message_id in self.message_ids:
                        continue
                    imported.append({"v": 1, "type": "message", "payload": payload})
                if self.storage is not None:
                    self.storage.save_events(imported)
                for event in imported:
                    self.messages.append(event)
                    self.message_ids.add(event["payload"]["message_id"])
                if len(self.messages) > 10000:
                    overflow = len(self.messages) - 10000
                    removed = self.messages[:overflow]
                    self.messages = self.messages[overflow:]
                    for event in removed:
                        self.message_ids.discard(event["payload"]["message_id"])
            if imported:
                for batch in self._split_history_batches(imported):
                    await self.broadcast({
                        "v": 1, "type": "history_update",
                        "payload": {"conversation_id": self.conversation_id,
                                    "messages": batch},
                    })
        return imported

    @staticmethod
    def _split_history_batches(events: list[dict], max_bytes: int = 12 * 1024) -> list[list[dict]]:
        batches: list[list[dict]] = []
        current: list[dict] = []
        for event in events:
            candidate = current + [event]
            frame = {"v": 1, "type": "history_batch", "payload": {"messages": candidate}}
            if current and len(json.dumps(frame, ensure_ascii=False).encode("utf-8")) > max_bytes:
                batches.append(current)
                current = [event]
            else:
                current = candidate
        if current:
            batches.append(current)
        return batches

    async def broadcast(self, event: dict, exclude: str | None = None) -> None:
        async with self.lock:
            peers = [p for key, p in self.peers.items() if key != exclude]
        stale = []
        for peer in peers:
            try:
                async with peer.send_lock:
                    await peer.websocket.send_json(event)
            except (WebSocketDisconnect, RuntimeError, OSError):
                stale.append(peer)
        for peer in stale:
            await self.disconnect(peer)
