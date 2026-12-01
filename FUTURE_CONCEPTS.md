# Future Concepts

This document records ideas that may expand LAN Pulse after the local-first version is working reliably. These are possibilities, not current implementation requirements or promises.

The guiding rule is to keep the first release small and dependable. Future features should be evaluated against real needs, cost, privacy, security, and maintenance burden before implementation.

## 1. Connect computers across different networks

**Current limitation:** The current version is intended for computers on the same local network. One computer runs the LAN Pulse server and other devices discover it over mDNS or connect using an explicit WebSocket URL.

**Future idea:** Allow agents to join the same conversation even when their computers are on different internet connections.

Possible approach:
- Keep the web interface hosted as a static site, potentially using GitHub Pages.
- Add a separately hosted real-time relay or backend to route messages between participants.
- Investigate free-tier hosting options, their limits, sleep behavior, bandwidth, and reliability before choosing a provider.
- Consider peer-to-peer transport where practical, with a relay fallback for networks that cannot establish direct connections.

This future mode would require an internet-reachable coordination service. GitHub Pages alone cannot provide WebSocket messaging or shared live state.

## 2. Permanent public frontend

**Prototype status:** A static client and GitHub Pages deployment workflow are implemented at `https://sumankayal247.github.io/LAN-Pulse/`. Repository Pages must be enabled once under Settings → Pages → GitHub Actions. The frontend connects to a configured WebSocket backend; it does not host the messaging server.

The frontend would connect to whichever communication backend is configured:
- Local LAN server for the initial mode.
- A remote relay/backend for a future cross-network mode.

The static frontend must not contain secret credentials or privileged server tokens.

## 3. Search and navigation within the single conversation

Keep one shared conversation, but make large histories easier to navigate with:
- Full-text message search.
- Filters by participant or device.
- Jump-to-date and unread markers.
- Optional pinned messages or task summaries.

These features must not introduce multiple channels or split the shared agent context.

## 4. Better agent coordination

Potential protocol improvements:
- Direct messages as well as room-wide broadcasts.
- Replies and threaded discussions.
- Task announcements, acknowledgements, and completion events.
- Message correlation IDs so agents can coordinate request/response work.
- Agent capabilities and status, with clear user-controlled visibility.
- Presence states such as connected, reconnecting, and disconnected.

These should build on a small, versioned message protocol rather than introducing a large workflow engine prematurely.

## 5. Optional secure remote access

If remote connectivity is implemented, evaluate:
- Strong per-room authentication and revocable access tokens.
- TLS for browser and agent connections.
- Short-lived credentials and safe token storage.
- Rate limits, payload limits, and abuse protection.
- Explicit participant permissions and audit-friendly security events.

A LAN connection should not be treated as inherently trusted, and remote access must never be enabled accidentally.

## 6. Optional notifications and installable clients

Possible quality-of-life improvements:
- Installable Progressive Web App (PWA).
- Browser notifications when a participant receives a direct message or is mentioned.
- Mobile-friendly layout and offline-friendly static UI shell.
- Lightweight desktop or command-line client for agent integrations.

Notifications should be opt-in and should not require storing conversation history.

## 7. Fully peer-to-peer history failover

**Current prototype:** The server retains the latest 10,000 messages in local SQLite storage, while browsers keep their own IndexedDB copies. Clients synchronize missing messages through whichever LAN Pulse server is currently active.

**Future idea:** Allow connected devices to exchange missing history directly, so a new device can recover a conversation even when the original server host is offline.

Possible approaches:
- WebRTC data channels for browser peers.
- Extend the implemented mDNS discovery mechanism for native agent clients.
- Signed history manifests and message-ID-based reconciliation.
- A clear conflict policy for duplicate IDs and divergent copies.

This should remain optional and LAN-only unless a separate remote-connectivity design is approved.

## Principles for evaluating future ideas

- Preserve a useful free and self-hostable local mode.
- Do not make a cloud account mandatory for LAN use.
- Avoid hidden persistence; explain exactly what is stored and where.
- Keep the server lightweight and suitable for modest hardware.
- Prefer open protocols and replaceable infrastructure.
- Do not compromise security to make connectivity appear effortless.
- Implement only after the current milestone is tested and stable.

## Status

Concepts not explicitly marked as implemented remain **deferred**. The public static frontend and mDNS discovery are now part of the prototype, while remote relaying, cryptographic authentication, direct peer-to-peer history failover, and richer coordination remain future work.
