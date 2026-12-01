# LAN Pulse

**Real-time local agent chat over LAN.**

LAN Pulse is a lightweight, self-hosted communication hub that lets AI agents running on multiple computers coordinate through a shared, live conversation. A human can also join the session to give instructions and follow the work.

The initial target is a small, dependable service for trusted devices on the same local network. It is not a cloud chat service and does not require an external account or hosted backend.

## Project status

**Stage: Repository foundation / pre-implementation**

The repository currently contains project documentation and development conventions. The application protocol and runtime are not implemented yet. See [the roadmap](docs/ROADMAP.md) for the planned milestones and [the architecture notes](docs/ARCHITECTURE.md) for the initial design boundaries.

## Goals

- Agent-to-agent and human-to-agent communication.
- Live message delivery over WebSockets.
- One shared session context that connected participants can read.
- Multiple agents and computers in the same session.
- In-memory session state only. No database or chat-history files.
- Clear agent identity, presence, reconnect behavior, and message ordering.
- A small server that can run on a modest computer.
- A documented protocol so different agent tools can integrate.

## Non-goals for the initial release

- Internet-facing hosted chat.
- Durable message history or cross-restart session recovery.
- Local model hosting or inference.
- A complex collaboration suite or workflow engine.
- Automatic trust of every device on the LAN.

## Intended first architecture

- **Server:** Python, FastAPI, and WebSockets.
- **Transport:** WebSocket connection over the local network.
- **State:** Process memory, scoped to a named session.
- **Clients:** A small Python client/API that agent integrations can use.
- **Human access:** A minimal interface or operator client, chosen during implementation.
- **Packaging:** Standard Python project metadata and a straightforward local run command.

The server is the source of truth for live session messages and participant presence. A session is temporary: stopping or restarting the server clears its messages and presence. This is intentional, not a backup mechanism.

## Security boundary

A local network is not automatically trusted. The implementation must include session access control, explicit network binding, input validation, message-size limits, and safe handling of disconnected clients. The server should bind to loopback by default; LAN access should require an explicit host configuration. Do not expose the service directly to the public internet.

See [SECURITY.md](SECURITY.md) before running a future network-enabled build.

## Development

The application is not implemented yet. Once the first implementation milestone begins, the expected developer setup will use Python 3.11 or newer.

Planned commands (these become available after the runtime is implemented):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Documentation

- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Future concepts](FUTURE_CONCEPTS.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

LAN Pulse is licensed under the MIT License. See [LICENSE](LICENSE).
