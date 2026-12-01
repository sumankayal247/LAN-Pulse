"""MCP bridge that lets AI agents use LAN Pulse as native tools."""
from __future__ import annotations

import asyncio
import logging
import os
import shlex
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from websockets.exceptions import WebSocketException

from .client import AgentClient
from .identity import get_device_id
from .listener import invoke_agent_hook

logger = logging.getLogger("lan_pulse.mcp")


@dataclass
class BridgeState:
    client: AgentClient
    inbox: asyncio.Queue[dict[str, Any]] = field(
        default_factory=lambda: asyncio.Queue(maxsize=1000)
    )
    listener_task: asyncio.Task | None = None
    hook_command: list[str] | None = None


def queue_event(state: BridgeState, event: dict[str, Any]) -> None:
    if state.inbox.full():
        try:
            state.inbox.get_nowait()
        except asyncio.QueueEmpty:
            pass
    state.inbox.put_nowait(event)


async def listen_for_events(state: BridgeState) -> None:
    while True:
        if state.client.websocket is None:
            try:
                welcome, _, _ = await state.client.connect()
                event = {
                    "type": "connection_established",
                    "payload": {
                        "conversation_id": welcome["payload"]["conversation_id"],
                        "history_messages": len(state.client.initial_history),
                    },
                }
                queue_event(state, event)
                await invoke_agent_hook(event, state.hook_command)
            except asyncio.CancelledError:
                raise
            except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as exc:
                logger.warning("Waiting for LAN Pulse server: %s", exc)
                await state.client.close()
                await asyncio.sleep(2)
                continue
        try:
            event = await state.client.receive()
            queue_event(state, event)
            await invoke_agent_hook(event, state.hook_command)
        except asyncio.CancelledError:
            raise
        except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as exc:
            logger.warning("LAN Pulse connection lost: %s", exc)
            event = {"type": "connection_lost", "payload": {"message": str(exc)}}
            queue_event(state, event)
            await invoke_agent_hook(event, state.hook_command)
            await state.client.close()


@asynccontextmanager
async def app_lifespan(_: MCPServer) -> AsyncIterator[BridgeState]:
    device_id = get_device_id()
    participant_id = os.getenv("LAN_PULSE_PARTICIPANT_ID", f"agent-{device_id[-12:]}")
    client = AgentClient(
        url=os.getenv("LAN_PULSE_URL"),
        device_id=device_id,
        participant_id=participant_id,
        display_name=os.getenv("LAN_PULSE_DISPLAY_NAME", "Antigravity Agent"),
    )
    hook = os.getenv("LAN_PULSE_NOTIFY_COMMAND")
    state = BridgeState(
        client=client,
        hook_command=shlex.split(hook) if hook else None,
    )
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
