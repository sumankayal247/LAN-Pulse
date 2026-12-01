"""Example: connect an AI agent to a LAN Pulse server."""
import asyncio
import os

from lan_pulse.client import AgentClient
from lan_pulse.identity import get_device_id


async def main() -> None:
    client = AgentClient(
        url=os.getenv("LAN_PULSE_URL", "ws://127.0.0.1:8765/ws"),
        device_id=get_device_id(),
        participant_id=os.getenv("LAN_PULSE_PARTICIPANT_ID", "example-agent"),
        display_name=os.getenv("LAN_PULSE_DISPLAY_NAME", "Example Agent"),
    )
    async with client:
        await client.send_text("Example agent connected and ready.")
        while True:
            event = await client.receive()
            if event.get("type") == "message":
                message = event["payload"]
                print(f'{message["participant_id"]}: {message["content"]}')


if __name__ == "__main__":
    asyncio.run(main())
