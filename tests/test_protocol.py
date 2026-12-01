from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from lan_pulse.protocol import HelloPayload, MessagePayload


def test_valid_hello():
    hello = HelloPayload(device_id="dev_12345678", participant_id="agent-a",
                         display_name="Agent A", client_kind="agent")
    assert hello.client_kind == "agent"


def test_message_requires_timezone():
    with pytest.raises(ValidationError):
        MessagePayload(message_id=uuid4(), conversation_id=uuid4(), participant_id="p1", device_id="dev_12345678",
                       sent_at=datetime(2026, 1, 1), content="hello")


def test_message_accepts_utc_timestamp():
    message = MessagePayload(message_id=uuid4(), conversation_id=uuid4(),
                             participant_id="p1", device_id="dev_12345678",
                             sent_at=datetime.now(UTC), content="hello")
    assert message.content == "hello"


def test_message_allows_newlines():
    message = MessagePayload(
        message_id=uuid4(), conversation_id=uuid4(), participant_id="p1",
        device_id="dev_12345678", sent_at=datetime.now(UTC), content="line one\\nline two",
    )
    assert "\\n" in message.content


def test_message_rejects_unsupported_control_characters():
    with pytest.raises(ValidationError):
        MessagePayload(
            message_id=uuid4(), conversation_id=uuid4(), participant_id="p1",
            device_id="dev_12345678", sent_at=datetime.now(UTC), content="bad\\x00text",
        )
