# Contributing to LAN Pulse

Thank you for considering a contribution to LAN Pulse. Contributions, bug reports, documentation improvements, tests, and thoughtful feature proposals are welcome.

LAN Pulse is currently in its repository-foundation stage. The initial implementation is intended to be a lightweight, local-first communication hub for human users and AI agents.

## Before starting

1. Read the [README](README.md), [architecture notes](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md), and [future concepts](FUTURE_CONCEPTS.md).
2. Check existing issues and pull requests to avoid duplicating work.
3. For a significant feature or architectural change, open an issue first so the scope can be discussed before implementation.
4. Keep the first release focused on reliable communication between devices on the same LAN. Future concepts are not automatically part of the current scope.

## Suggested contribution workflow

1. Fork the repository.
2. Create a focused branch from `main`, for example `feat/agent-presence` or `fix/reconnect-handling`.
3. Make a small, focused change.
4. Add or update tests and documentation where appropriate.
5. Run the relevant checks locally.
6. Commit with a clear message describing the change.
7. Open a pull request against `sumankayal247/LAN-Pulse:main`.

Do not combine unrelated changes in one pull request.

## Development expectations

The implementation toolchain and exact commands will be documented when the first application code is added. Until then:

- Follow the existing project structure and documented architecture.
- Prefer simple, maintainable solutions over premature abstraction.
- Keep the server lightweight and suitable for modest computers.
- Preserve the local-only mode as a first-class use case.
- Keep protocol changes documented and consider compatibility between agent clients.
- Include tests for behavior changes and bug fixes.
- Update documentation when setup, behavior, configuration, or protocol details change.

## Important project principles

- **No automatic chat persistence:** The initial design keeps shared session state in memory. Do not add a database, automatic chat-history files, or cross-restart recovery without an explicit project decision.
- **Security matters on a LAN:** Validate input, enforce room/session boundaries, limit payload sizes, and avoid exposing secrets.
- **No embedded credentials:** Never commit API keys, passwords, access tokens, private URLs, or personal data. Use environment variables and documented example configuration.
- **Respect user privacy:** Do not add telemetry or external services without clear disclosure and an explicit design decision.
- **Keep future ideas separate:** Cross-network relays, hosted backends, and other items in [FUTURE_CONCEPTS.md](FUTURE_CONCEPTS.md) require separate discussion before implementation.

## Pull request checklist

- [ ] The change has a clear, focused purpose.
- [ ] Relevant tests are included or updated.
- [ ] Documentation is updated where needed.
- [ ] No secrets or personal data are included.
- [ ] No unapproved persistence or external service dependency is introduced.
- [ ] The change follows the current architecture and roadmap, or explains why a change is needed.

## Reporting bugs and requesting features

When opening an issue, include enough detail to reproduce or understand the request:

- What you expected to happen.
- What actually happened.
- Steps to reproduce, if applicable.
- Relevant operating system, runtime, and version information.
- Logs or screenshots with secrets and personal information removed.

For feature requests, explain the problem being solved and why it belongs in LAN Pulse.

## Code of conduct

Be respectful, constructive, and welcoming. Critique ideas and code without attacking people. Harassment, discrimination, and abusive behavior are not acceptable.

## License of contributions

By submitting a contribution, you agree that it may be distributed under the project's [MIT License](LICENSE). You retain the copyright to your contribution; this statement does not transfer ownership to the project maintainer.
