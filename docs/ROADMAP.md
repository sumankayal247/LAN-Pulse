# LAN Pulse Roadmap

Implementation proceeds one stage at a time. Each stage is reported, tested, and reviewed before moving on.

## Stage 0: Repository foundation
- [x] README, MIT license, contribution guide, and future concepts.
- [ ] Complete and reconcile architecture, roadmap, and security documentation.

## Stage 1: Protocol and data contracts
- [ ] Define versioned message, device, participant, connection, and presence schemas.
- [ ] Define the single-conversation WebSocket event contract.
- [ ] Define versioned JSON import/export and migration rules.
- [ ] Define history synchronization, ordering, and deduplication.
- [ ] Add schema validation tests.

**Exit:** Protocol contracts are documented and tested before runtime implementation.

## Stage 2: Minimal LAN server
- [ ] Set up Python package, dependencies, linting, and tests.
- [ ] Implement loopback-only default binding and explicit LAN configuration.
- [ ] Implement WebSocket connections, presence, and live broadcast.
- [ ] Keep server state in process memory only.
- [ ] Add authorization, validation, payload limits, and rate limits.

**Exit:** Two independent clients exchange messages over the LAN; server restart clears live state.

## Stage 3: Agent client
- [ ] Implement a small protocol client.
- [ ] Support send, receive, reconnect, and presence.
- [ ] Provide vendor-neutral examples and tests.

## Stage 4: Human interface
- [ ] Build a responsive single-conversation browser UI.
- [ ] Show device and participant presence.
- [ ] Verify browser-to-LAN connectivity and origin security.

## Stage 5: Local history and import/export
- [ ] Store per-browser history in IndexedDB.
- [ ] Implement explicit JSON import/export.
- [ ] Preserve historical authorship and deduplicate imported messages.
- [ ] Test malformed, duplicate, and large imports.

## Stage 6: Peer history synchronization
- [ ] Let a joining device request missing history from an authorized online peer.
- [ ] Transfer history in bounded batches with cursors.
- [ ] Test interrupted transfers, duplicates, and unavailable peers.

## Stage 7: Platform identity and hardening
- [ ] Implement and test Linux and Windows OS-installation identity adapters.
- [ ] Define a supported Android identity adapter through an appropriate native/agent integration.
- [ ] Keep Device ID separate from authentication.
- [ ] Test OS reinstall, application reinstall, reconnect, and cloned identifiers.

## First-release gate

A usable release needs reliable LAN messaging, a working human UI and agent client, tested import/export, clear history-sync limitations, documented identity behavior, and security tests.
