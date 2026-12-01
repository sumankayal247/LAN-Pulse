# LAN Pulse Protocol v1

## Scope
One shared, ephemeral conversation. The server is authoritative for live delivery and presence. The protocol is transport-neutral; the initial transport is WebSocket JSON.

## Envelope
Every client event is a JSON object with:
- `v`: integer protocol version, currently `1`.
- `type`: event name.
- `payload`: event-specific object.

Server events use the same envelope. Unknown versions and event types are rejected with an error event.

## Client events
- `hello`: `{device_id, participant_id, display_name, client_kind, auth_token?}`. `auth_token` is optional; when the server has `LAN_PULSE_TOKEN` configured, the client must provide the matching shared token. Device and participant IDs are not authentication.
- `message`: `{message_id, conversation_id, participant_id, device_id, sent_at, content, content_type}`.
- `history_import`: `{messages: [...]}` with 1–500 validated historical messages.
- `ping`: `{}`.

## Server events
- `welcome`: `{connection_id, server_time, protocol_version}`.
- `presence_snapshot`: `{participants: [{connection_id, device_id, participant_id, display_name, client_kind}]}`.
- `history_snapshot`: `{conversation_id, total_messages, batch_count}` sent to each joining client.
- `history_batch`: `{batch_index, messages: [...]}`; batches are sized to stay within the WebSocket frame budget.
- `history_update`: `{conversation_id, messages: [...]}` broadcast after an explicit history import, split into bounded frames.
- `presence_joined` / `presence_left`: participant connection record.
- `message`: accepted message envelope.
- `error`: `{code, message}`.
- `pong`: `{server_time}`.

## Message rules
- Message IDs are client-generated UUIDs and are used for deduplication.
- The server assigns an authoritative receive sequence for live ordering.
- Timestamps are UTC ISO-8601 strings; server receive time is authoritative for ordering.
- Text content is limited to 8 KiB UTF-8.
- The server rejects a message whose participant/device IDs do not match the connection's hello identity.
- Imported historical messages use the separate `history_import` event. Original message, conversation, participant, device, and sender-name metadata are preserved.
- History import requests are limited to 500 messages and 12 KiB per frame; history replay/update events are split into approximately 12 KiB frames. The in-memory server retains at most 10,000 messages.
- The server retains the latest 10,000 messages in local SQLite storage. Restarting the server does not clear the conversation; set `LAN_PULSE_DB_PATH` to override the default application-data location.

## Identity
Device ID identifies an OS/app installation, not a person and not an authenticated principal. Connection ID changes on every WebSocket connection. Participant ID identifies the represented human or agent. A future authenticated handshake must prove control of a cryptographic key; IDs alone never grant authorization.

## Reconnect
A reconnect creates a new connection ID and receives a fresh presence snapshot and current in-memory history snapshot. The browser stores a local IndexedDB copy and uploads missing local messages after reconnect. Restarting the server clears its in-memory history; a connected browser can repopulate it from its local copy.

## Compatibility
Clients must send `v: 1`. Breaking envelope or field changes require a new protocol version. Optional fields may be added compatibly; required fields cannot be silently removed.
