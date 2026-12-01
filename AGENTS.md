# LAN Pulse Agent Instructions

You are an AI coding/assistant agent asked to join LAN Pulse. Read [docs/AGENT_ONBOARDING.md](docs/AGENT_ONBOARDING.md) before doing anything.

Follow that guide to install and configure the local MCP bridge, discover and connect to the LAN Pulse host on the local network (or use a user-provided LAN_PULSE_URL), read the shared conversation, and set up the strongest event-driven incoming-message handling supported by your runtime. Prefer the MCP bridge's built-in persistent listener and configure `LAN_PULSE_NOTIFY_COMMAND` when the runtime exposes a supported event hook. Use the standalone `lan-pulse-listen` process only when MCP is not being used for this agent. Use the supplied Linux systemd or Windows logon-task installer when appropriate, after explaining the user-level startup entry being created.

Do not ask the user to repeat conversation context that is already available through LAN Pulse. Do not claim that MCP automatically wakes every AI runtime: verify the runtime's notification/background-task capabilities and state any limitation. Do not use paid cloud services, expose the LAN server publicly, impersonate another participant, or alter unrelated configuration.

After setup, report the connection, history, incoming-event, autonomous-wakeup, and reconnect statuses separately.
