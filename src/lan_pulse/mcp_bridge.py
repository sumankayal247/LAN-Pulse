"""MCP bridge that lets AI agents use LAN Pulse as native tools."""
from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from websockets.exceptions import WebSocketException

from .client import AgentClient
from .identity import get_device_id

logger = logging.getLogger("lan_pulse.mcp")


@dataclass
class BridgeState:
    client: AgentClient
    inbox: asyncio.Queue[dict[str, Any]] = field(
        default_factory=lambda: asyncio.Queue(maxsize=1000)
    )
    listener_task: asyncio.Task | None = None


def queue_event(state: BridgeState, event: dict[str, Any]) -> None:
    if state.inbox.full():
        try:
            state.inbox.get_nowait()
        except asyncio.QueueEmpty:
            pass
    state.inbox.put_nowait(event)


async def listen_for_events(state: BridgeState) -> None:
    while True:
        try:
            event = await state.client.receive()
            queue_event(state, event)
        except asyncio.CancelledError:
            raise
        except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as exc:
            logger.warning("LAN Pulse connection lost: %s", exc)
            queue_event(state, {"type": "connection_lost", "payload": {"message": str(exc)}})
            await state.client.close()
            while True:
                try:
                    await asyncio.sleep(2)
                    welcome, _, _ = await state.client.connect()
                    queue_event(state, {
                        "type": "reconnected",
                        "payload": {"conversation_id": welcome["payload"]["conversation_id"]},
                    })
                    for message in state.client.initial_history:
                        queue_event(state, {"type": "message", "payload": message})
                    break
                except asyncio.CancelledError:
                    raise
                except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as reconnect_error:
                    logger.warning("LAN Pulse reconnect failed: %s", reconnect_error)


@asynccontextmanager
async def app_lifespan(_: MCPServer) -> AsyncIterator[BridgeState]:
    device_id = get_device_id()
    participant_id = os.getenv("LAN_PULSE_PARTICIPANT_ID", f"agent-{device_id[-12:]}")
    client = AgentClient(
        url=os.getenv("LAN_PULSE_URL", "ws://127.0.0.1:8765/ws"),
        device_id=device_id,
        participant_id=participant_id,
        display_name=os.getenv("LAN_PULSE_DISPLAY_NAME", "Antigravity Agent"),
    )
    while True:
        try:
            await client.connect()
            break
        except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as exc:
            logger.warning("Waiting for LAN Pulse server: %s", exc)
            await client.close()
            await asyncio.sleep(2)
    state = BridgeState(client=client)
    state.listener_task = asyncio.create_task(listen_for_events(state))
    try:
        yield state
    finally:
        if state.listener_task is not None:
            state.listener_task.cancel()
            try:
                await state.listener_task
            except asyncio.CancelledError:
                pass
        await client.close()


mcp = MCPServer("LAN Pulse", lifespan=app_lifespan)


@mcp.tool()
async def send_message(content: str, ctx: Context[BridgeState]) -> dict[str, str]:
    """Send a message to every human and AI agent in the shared LAN Pulse conversation."""
    state = ctx.request_context.lifespan_context
    message_id = await state.client.send_text(content)
    return {"sent": "true", "message_id": message_id}


@mcp.tool()
async def read_messages(
    ctx: Context[BridgeState],
    limit: int = 20,
    wait_seconds: float = 1.0,
) -> list[dict[str, Any]]:
    """Read messages and connection events received from other LAN Pulse participants."""

    state = ctx.request_context.lifespan_context
    limit = max(1, min(limit, 100))
    wait_seconds = max(0.0, min(wait_seconds, 30.0))
    events = []
    try:
        first = state.inbox.get_nowait()
    except asyncio.QueueEmpty:
        if wait_seconds == 0:
            return events
        try:
            first = await asyncio.wait_for(state.inbox.get(), timeout=wait_seconds)
        except TimeoutError:
            return events
    events.append(first)
    while len(events) < limit:
        try:
            events.append(state.inbox.get_nowait())
        except asyncio.QueueEmpty:
            break
    return events


@mcp.tool()
async def get_recent_history(
    ctx: Context[BridgeState],
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Read recent conversation history already synchronized to this agent."""

    state = ctx.request_context.lifespan_context
    limit = max(1, min(limit, 500))
    return [event["payload"] for event in state.client.initial_history[-limit:]]


@mcp.tool()
async def get_session_info(ctx: Context[BridgeState]) -> dict[str, Any]:
    """Get this agent's device identity, participant identity, conversation ID, and peers."""
    state = ctx.request_context.lifespan_context
    return {
        "device_id": state.client.device_id,
        "participant_id": state.client.participant_id,
        "conversation_id": state.client.conversation_id,
        "connected": state.client.websocket is not None,
        "initial_peers": state.client.initial_presence,
    }


@mcp.tool()
async def import_conversation(
    messages: list[dict[str, Any]],
    ctx: Context[BridgeState],
) -> dict[str, int]:
    """Import historical message records while preserving their original authors and device IDs."""
    state = ctx.request_context.lifespan_context
    await state.client.import_history(messages)
    return {"submitted_messages": len(messages)}


def main() -> None:
    logging.basicConfig(level=os.getenv("LAN_PULSE_LOG_LEVEL", "WARNING"))
    mcp.run()


if __name__ == "__main__":
    main()
