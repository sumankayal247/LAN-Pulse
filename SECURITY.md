# Security Policy

## Supported scope

LAN Pulse is currently an early development prototype for controlled testing on a trusted, isolated local network. A LAN is not automatically trusted.

## Current prototype limitations

The current prototype does **not** yet provide authentication, cryptographic device proof, access authorization, or rate limiting. Device IDs are self-reported by clients and can be spoofed. Browser Origin validation, WebSocket frame limits, message schema validation, and bounded in-memory history are implemented, but they do not replace authentication.

**Do not use the current prototype on an untrusted network or expose it to the public internet.**

## Required safeguards before production

- Bind the server to loopback by default; require explicit configuration for LAN listening.
- Authenticate clients and authorize access to the shared conversation.
- Use cryptographic proof of device identity; never treat Device ID, IP address, or MAC address as a credential.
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
