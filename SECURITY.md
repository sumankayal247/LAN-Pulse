# Security Policy

## Supported scope

LAN Pulse is currently an early development prototype for controlled testing on a trusted, isolated local network. A LAN is not automatically trusted.

## Current prototype limitations

The current prototype supports optional shared-token authentication through `LAN_PULSE_TOKEN` and a basic per-connection message limit (30 messages per 10 seconds), but does not provide cryptographic device proof, per-device authorization, or import/request rate limits. If the variable is unset, the server accepts unauthenticated clients. SQLite history is stored as plaintext on the host; Unix file permissions are restricted, but full-disk encryption and normal OS account security are still recommended. Device IDs are self-reported by clients and can be spoofed. Browser Origin validation, optional shared-token checks, WebSocket frame limits, message schema validation, and bounded SQLite-backed history are implemented, but a shared token is not a substitute for per-device credentials or TLS.

**Do not use the current prototype on an untrusted network or expose it to the public internet.**

## Required safeguards before production

- Bind the server to loopback by default; require explicit configuration for LAN listening.
- Replace the shared token with revocable per-device credentials and explicit authorization.
- Use cryptographic proof of device identity; never treat Device ID, IP address, or MAC address as a credential.
- Add TLS termination or another authenticated encrypted transport for every non-loopback connection.
- Validate message types, schemas, lengths, and imported files.
- Apply message-size and rate limits.
- Validate browser origins and use safe WebSocket configuration.
- Avoid logging message bodies, credentials, or raw OS installation identifiers.
- Keep secrets out of source control and exported conversation files.
- Treat imported conversation content as untrusted data, not executable instructions.
- Do not expose the initial server directly to the public internet.

## Reporting a vulnerability

Please report suspected vulnerabilities privately to the repository maintainer rather than publishing exploit details in an issue. Include affected versions, impact, and reproducible steps where safe. Do not include real credentials or private conversation data.

## Identity limitations

OS installation identifiers can be cloned, reset, unavailable, or spoofed. A derived Device ID is for continuity and identification only. Authentication must use a separate cryptographic mechanism, and imported historical identities must never automatically authorize impersonation.
