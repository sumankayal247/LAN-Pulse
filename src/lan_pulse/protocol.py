"""Validated protocol models for LAN Pulse v1."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROTOCOL_VERSION = 1
MAX_MESSAGE_CHARS = 8 * 1024


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    v: Literal[1] = PROTOCOL_VERSION
    type: str = Field(min_length=1, max_length=40)
    payload: dict


class HelloPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=8, max_length=80)
    participant_id: str = Field(min_length=1, max_length=80)
    display_name: str = Field(min_length=1, max_length=80)
    client_kind: Literal["human", "agent"]
    auth_token: str | None = Field(default=None, min_length=16, max_length=256)


class MessagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: UUID
    conversation_id: UUID
    participant_id: str = Field(min_length=1, max_length=80)
    device_id: str = Field(min_length=8, max_length=80)
    sent_at: datetime
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    content_type: Literal["text"] = "text"
    sender_name: str | None = Field(default=None, max_length=80)
    sequence: int | None = Field(default=None, ge=1)
    received_at: datetime | None = None

    @field_validator("content")
    @classmethod
    def reject_unsafe_control_characters(cls, value: str) -> str:
        if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
            raise ValueError("content contains unsupported control characters")
        return value

    @field_validator("sent_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("sent_at must include a timezone")
        return value.astimezone(UTC)



class HistoryImportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[MessagePayload] = Field(min_length=1, max_length=500)
