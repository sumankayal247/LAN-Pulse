# Conversation Import and Export v1

LAN Pulse offers explicit, user-triggered JSON import and export. It does not silently write server-side chat history to disk.

## Export format

The downloaded file uses:
- `format`: `lan-pulse-export`
- `version`: integer `1`
- `exported_at`: UTC ISO-8601 timestamp
- `messages`: array of message records

The JSON Schema is in [schemas/conversation-export-v1.schema.json](../schemas/conversation-export-v1.schema.json).

## Identity and authorship preservation

Import must preserve each message's:
- `message_id`
- `conversation_id`
- `participant_id`
- `device_id`
- `sender_name`, when present
- original timestamp and content

Importing on a new device must never rewrite the author or origin device. The current device identity applies only to new messages it sends.

## Merge behavior

- Messages are merged by `message_id`.
- Duplicate IDs are ignored by the live server and overwritten by the same record in the browser's local IndexedDB store.
- Historical messages from older conversation IDs remain identifiable as historical records inside the one shared app timeline.
- The browser sends missing local history to the active LAN server in batches of at most 500 messages.
- The server keeps at most 10,000 messages in memory and does not write them to disk.

## Validation and limits

- Maximum import file size: 100 MiB in the browser.
- Maximum messages per import file: 10,000. Exports include the latest 10,000 local messages.
- Maximum live history-import batch: 500 messages.
- Message content must be non-empty text and no longer than 8 KiB.
- Malformed or unsupported export versions are rejected.

## Privacy

The browser's IndexedDB copy remains on that browser profile and origin. Export creates a file only after the user presses Export. Users should protect exported files because they contain conversation content and participant/device identifiers.
