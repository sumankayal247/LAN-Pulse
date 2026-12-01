"""Persistent LAN Pulse listener with an optional agent-runtime event hook.

The listener is transport/runtime neutral: it emits one JSON event per line to
stdout and can invoke a configured local command with the event JSON on stdin.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import shlex
import sys
from typing import Any

from websockets.exceptions import WebSocketException

from .client import AgentClient
from .identity import get_device_id

logger = logging.getLogger("lan_pulse.listener")


def parse_hook_command(value: str | None) -> list[str] | None:
    if not value:
        return None
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, list) and parsed and all(isinstance(item, str) and item for item in parsed):
        return parsed
    return shlex.split(value, posix=os.name != "nt")


async def invoke_agent_hook(event: dict[str, Any], command: list[str] | None) -> None:
    if not command:
        return
    encoded = json.dumps(event, ensure_ascii=False)
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=None,
        )
        try:
            await asyncio.wait_for(
                process.communicate(encoded.encode("utf-8")),
                timeout=float(os.getenv("LAN_PULSE_HOOK_TIMEOUT", "10")),
            )
            if process.returncode:
                logger.warning("Agent event hook exited with status %s", process.returncode)
        except TimeoutError:
            process.kill()
            await process.wait()
            logger.warning("Agent event hook timed out")
    except OSError:
        logger.exception("Could not start the configured agent event hook")


async def dispatch_event(event: dict[str, Any], command: list[str] | None) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)
    await invoke_agent_hook(event, command)


async def run_listener(url: str | None, hook_command: list[str] | None) -> None:
    device_id = get_device_id()
    client = AgentClient(
        url=url,
        device_id=device_id,
        participant_id=os.getenv("LAN_PULSE_PARTICIPANT_ID", f"agent-{device_id[-12:]}"),
        display_name=os.getenv("LAN_PULSE_DISPLAY_NAME", "LAN Pulse Agent"),
    )
    delay = 1.0
    try:
        while True:
            try:
                welcome, presence, history = await client.connect()
                await dispatch_event({
                    "type": "connection_established",
                    "payload": {
                        "conversation_id": welcome["payload"]["conversation_id"],
                        "participants": presence["payload"]["participants"],
                        "history": history["payload"]["messages"],
                    },
                }, hook_command)
                delay = 1.0
                while True:
                    event = await client.receive()
                    await dispatch_event(event, hook_command)
            except asyncio.CancelledError:
                raise
            except (WebSocketException, OSError, RuntimeError, ValueError, TimeoutError) as exc:
                logger.warning("LAN Pulse disconnected: %s", exc)
                await dispatch_event({
                    "type": "connection_lost",
                    "payload": {"message": str(exc)},
                }, hook_command)
                await client.close()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30.0)
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Continuously listen for LAN Pulse events and notify a local agent adapter."
    )
    parser.add_argument(
        "--url",
        default=os.getenv("LAN_PULSE_URL"),
        help="LAN Pulse WebSocket URL (or set LAN_PULSE_URL).",
    )
    parser.add_argument(
        "--hook",
        default=os.getenv("LAN_PULSE_NOTIFY_COMMAND"),
        help="Local command to receive each event as JSON on stdin.",
    )
    args = parser.parse_args()
    hook = parse_hook_command(args.hook)
    logging.basicConfig(
        level=os.getenv("LAN_PULSE_LOG_LEVEL", "INFO"),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        asyncio.run(run_listener(args.url, hook))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
