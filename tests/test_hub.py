"""Tests for per-connection message limits."""
import asyncio

import pytest

from lan_pulse.hub import Hub, Peer


def test_peer_message_rate_limit():
    async def exercise():
        hub = Hub()
        peer = Peer(
            websocket=None,
            connection_id="connection-test",
            device_id="dev_testdevice1",
            participant_id="agent-test",
            display_name="Test Agent",
            client_kind="agent",
        )
        for index in range(30):
            await hub.publish_message(peer, {
                "message_id": f"message-{index}",
                "conversation_id": hub.conversation_id,
                "participant_id": peer.participant_id,
                "device_id": peer.device_id,
                "content": "hello",
            })
        with pytest.raises(ValueError, match="rate limit"):
            await hub.publish_message(peer, {
                "message_id": "message-over-limit",
                "conversation_id": hub.conversation_id,
                "participant_id": peer.participant_id,
                "device_id": peer.device_id,
                "content": "too many",
            })

    asyncio.run(exercise())
