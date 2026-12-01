# LAN Pulse Roadmap

Implementation proceeds one stage at a time. Each stage is reported, tested, and reviewed.

## Stage 0: Repository foundation
- [x] README, MIT license, contribution guide, and future concepts.
- [x] Architecture, roadmap, security, protocol, and import/export documentation.

## Stage 1: Protocol and data contracts
- [x] Define versioned message, participant, connection, and presence contracts.
- [x] Define the single-conversation WebSocket event contract.
- [x] Define versioned JSON import/export format and schema.
- [x] Define history replay, ordering, bounded batches, and message deduplication.
- [x] Add protocol and server validation tests.

**Status:** Core v1 contracts implemented. Platform identity authentication and protocol migration tooling remain future work.

## Stage 2: Minimal LAN server
- [x] Set up Python package, dependencies, linting, and CI tests.
- [x] Loopback-only default binding and explicit LAN configuration.
- [x] WebSocket connections, presence, live broadcast, and history snapshots.
- [x] In-memory-only server state with a 10,000-message cap.
- [x] Schema validation, frame/content limits, and browser Origin validation.
- [ ] Add authentication, authorization, and rate limits.

**Status:** Functional development server. Not safe for untrusted networks until authentication and rate limiting are implemented.

## Stage 3: Agent client
- [x] Implement a vendor-neutral asynchronous WebSocket client.
- [x] Support connect, send, receive, initial history, and history import.
- [x] Provide a runnable example agent.
- [x] Add Antigravity-compatible MCP tools for send, receive, history, and session info.
- [x] Add reconnect management in the long-running MCP bridge.
- [ ] Add broader live-agent integration tests.

## Stage 4: Human interface
- [x] Build a responsive single-conversation browser UI.
- [x] Show connection state and participant activity.
- [x] Add automatic reconnect and browser-to-LAN origin validation.
- [ ] Improve detailed participant presence and mobile usability testing.

## Stage 5: Local history and import/export
- [x] Store per-browser history in IndexedDB.
- [x] Implement explicit versioned JSON import/export.
- [x] Preserve historical authorship and deduplicate imported messages.
- [x] Validate import structure, message IDs, sizes, and content limits.
- [ ] Add automated browser-level tests for malformed and large imports.

## Stage 6: History synchronization
- [x] Send current in-memory history to joining clients.
- [x] Let a browser restore missing local history to the active LAN server.
- [x] Transfer history in batches of up to 500 messages.
- [ ] Add direct peer-to-peer failover when the original server host is offline.
- [ ] Test interrupted transfers and multi-device failover.

**Important:** Current history synchronization uses the active LAN server as a temporary relay. It is not yet a fully decentralized peer-to-peer mesh.

## Stage 7: Platform identity and hardening
- [x] Implement Linux machine-id and Windows MachineGuid adapters.
- [x] Add an Android/Termux Settings.Secure.ANDROID_ID adapter.
- [x] Keep Device ID separate from authentication.
- [ ] Verify identity lifecycle on physical Linux, Windows, and Android devices.
- [ ] Add cryptographic device authentication and authorization.
- [ ] Test OS reinstall, application reinstall, and cloned identifiers.

## Current prototype status

The first end-to-end prototype is now implemented: LAN server, browser chat, local IndexedDB history, import/export, history replay/sync, Python agent client, and an Antigravity-compatible MCP bridge. CI runs protocol/server tests and linting. The prototype still requires hands-on testing across the user's Linux, Windows, and Android devices.

## Prototype completion gate

The first usable prototype includes live LAN chat, a browser UI, an agent client, local history, JSON import/export, and server-mediated history synchronization. Before real-world use on an untrusted LAN, authentication, rate limiting, platform identity verification, and browser-level testing must be completed.
