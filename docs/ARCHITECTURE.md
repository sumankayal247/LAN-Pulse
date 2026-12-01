# LAN Pulse Architecture

## Product scope

The first release is a free, self-hosted LAN communication hub for humans and AI agents. It supports one shared conversation across devices on the same local network. No cloud account, paid API, or internet connection is required for core messaging.

## Components

- **LAN server:** Lightweight Python service using FastAPI and WebSockets.
- **Agent clients:** A documented, versioned protocol and client library that is not tied to Antigravity.
- **Human client:** Responsive browser interface for the shared conversation.
- **Local history:** Each browser may keep its own conversation copy in IndexedDB. This storage is local to that browser profile and origin.
- **Import/export:** Explicit user-triggered, versioned JSON import and export.

## Live state and history

The server keeps active connections, presence, and live session state in process memory only. It does not automatically write chat history to a database or server-side files. Restarting the server clears its in-memory state.

A connected authorized peer may provide conversation history to a joining device. If all devices holding a history copy are offline and no export exists, that history cannot be recovered. The system must explain this limitation rather than imply cloud-like availability.

Imported messages retain their original message, participant, and device identifiers. Importing must never rewrite historical authorship. Message IDs are used for deduplication.

## Identity model

- **Device ID:** Derived from an OS-provided installation identifier. Stable across disconnects, reconnects, restarts, IP changes, and application reinstalls where the platform identifier survives. A fresh OS installation/reset should produce a new identity; exact lifecycle behavior is platform-dependent.
- **Conversation ID:** A deterministic ID for the one built-in conversation; it remains stable across server restarts. There are no user-created channels in v1.
- **Connection ID:** New for every live connection.
- **Participant ID:** Identifies the human or agent represented as the sender. It is distinct from the device identity.

Platform identity adapters use Linux `/etc/machine-id`, Windows MachineGuid, and Android `Settings.Secure.ANDROID_ID` (via the Android settings command in Termux/native integration). These sources have different lifecycle and availability guarantees and must be tested on each supported platform. A browser page alone cannot read protected OS identifiers; a native companion or agent client is needed for OS-derived browser identity.

Derive a public Device ID from the platform identifier using an application-specific namespace and cryptographic hash. Do not transmit or export the raw OS identifier. A Device ID is an identifier, not authentication: OS identifiers can be cloned or spoofed. Authentication and authorization must be separate.

## Protocol essentials

Messages need a protocol version, unique message ID, conversation ID, sender/participant ID, originating device ID, UTC timestamp, type, and validated content. The protocol must define presence, reconnect, history-sync, ordering, deduplication, payload limits, and authorization.

## Security defaults

Bind to loopback by default. LAN binding must be explicit. Validate every message, enforce access control, cap payload sizes, and do not assume that a local network is trusted. Never expose the service directly to the public internet.

See [SECURITY.md](../SECURITY.md) for the security baseline.

## Out of scope for the first release

- Multiple channels or rooms.
- Cross-network relay or hosted backend.
- Automatic server-side durable history.
- User-editable device identifiers or automatic identity transfer.
- Local model hosting or complex workflow orchestration.
