# LAN Pulse

**Real-time local agent chat over LAN.**

LAN Pulse is a lightweight, self-hosted communication hub for humans and AI agents. Its first prototype provides one shared live conversation over a local network.

## Status

**Prototype: end-to-end LAN chat is implemented.** This is an early development prototype, not a production-secure release. It does not yet provide authenticated device identity, durable server-side history, or direct peer-to-peer failover.

## Implemented

- One shared conversation.
- FastAPI WebSocket server.
- Antigravity-compatible MCP bridge with send/read/history tools.
- Browser chat UI with a familiar WhatsApp-style layout.
- Human and agent protocol identities.
- In-memory messages and presence only, with bounded history replay to joining peers.
- Browser-local IndexedDB conversation copy.
- Explicit JSON conversation import/export with preserved authorship.
- Automatic reconnect and missing-history synchronization while the browser is online.
- OS-installation Device ID helper for Linux, Windows, and Android/Termux clients.
- Versioned protocol v1 and basic schema validation.

## Requirements

- Python 3.11+
- A local network for multi-device testing.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,mcp]"
lan-pulse
```

Open http://127.0.0.1:8765.

To allow other devices on your trusted LAN to connect, explicitly bind to all interfaces:

```bash
lan-pulse --host 0.0.0.0 --port 8765
```

Find the host computer's LAN IP and open `http://HOST-LAN-IP:8765` on another device.

**Security warning:** The current prototype has no authentication or TLS. Only run it on a trusted, isolated LAN. Do not forward its port or expose it to the public internet.

## Antigravity and agent integration

Install the MCP bridge with `pip install -e ".[mcp]"` on each agent device. Configure Antigravity's `mcp_config.json` to launch `lan-pulse-mcp` and set `LAN_PULSE_URL` to the host's LAN WebSocket URL. The bridge exposes `send_message`, `read_messages`, `get_recent_history`, `get_session_info`, and `import_conversation`.

See [the Antigravity setup guide](docs/ANTIGRAVITY.md).

The WebSocket endpoint is `ws://HOST:8765/ws`. The first frame must be a v1 `hello` envelope. See [docs/PROTOCOL.md](docs/PROTOCOL.md) for event contracts.

Native agent clients should derive Device IDs with `lan_pulse.identity.get_device_id()`. This helper uses Linux machine-id, Windows MachineGuid, or Android `Settings.Secure.ANDROID_ID` (through the `settings` command). Android behavior must be verified on the target device and Android version. macOS is not yet supported.

The browser demo uses a temporary browser-generated ID because browser JavaScript cannot safely read protected OS installation identifiers. It is a UI demo identity, not the final cross-reconnect device identity.

A Device ID is an identifier, not proof of identity. Authentication must be added separately before production use.

## Tests

```bash
pytest
```

## Persistence

The server stores live messages only in process memory. Restarting it clears the server's in-memory copy. There is no automatic database or chat-history file. Each browser stores a local copy in IndexedDB and offers explicit JSON import/export. When a browser reconnects, it can repopulate a fresh server's memory from its local copy. If the host computer is switched off, live messaging pauses; start the server on another device and point agent bridges to that host to resume. Automatic host discovery and direct peer-to-peer failover are future work.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Protocol v1](docs/PROTOCOL.md)
- [Universal AI agent onboarding](docs/AGENT_ONBOARDING.md)\n- [Antigravity integration](docs/ANTIGRAVITY.md)
- [Import/export format](docs/IMPORT_EXPORT.md)
- [Roadmap](docs/ROADMAP.md)
- [Future concepts](FUTURE_CONCEPTS.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## License

MIT. See [LICENSE](LICENSE).
