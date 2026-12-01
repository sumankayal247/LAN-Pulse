#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 ws://HOST:8765/ws [hook-command]" >&2
  exit 2
fi

server_url="$1"
hook_command="${2:-}"
if [[ ! "$server_url" =~ ^wss?://.+/ws$ ]]; then
  echo "Expected a ws:// or wss:// URL ending in /ws" >&2
  exit 2
fi
listener="$(command -v lan-pulse-listen || true)"
if [[ -z "$listener" ]]; then
  echo "lan-pulse-listen is not on PATH. Activate the project's virtualenv first." >&2
  exit 1
fi
command -v systemctl >/dev/null || { echo "systemd user services are not available." >&2; exit 1; }

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/lan-pulse"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$config_dir" "$unit_dir"
{
  escaped_url=${server_url//\\/\\\\}; escaped_url=${escaped_url//\"/\\\"}
  printf 'LAN_PULSE_URL="%s"\n' "$escaped_url"
  if [[ -n "$hook_command" ]]; then
    escaped_hook=${hook_command//\\/\\\\}; escaped_hook=${escaped_hook//\"/\\\"}
    printf 'LAN_PULSE_NOTIFY_COMMAND="%s"\n' "$escaped_hook"
  fi
  if [[ -n "${LAN_PULSE_TOKEN:-}" ]]; then
    escaped_token=${LAN_PULSE_TOKEN//\\/\\\\}; escaped_token=${escaped_token//\"/\\\"}
    printf 'LAN_PULSE_TOKEN="%s"\n' "$escaped_token"
  fi
} > "$config_dir/listener.env"
chmod 600 "$config_dir/listener.env"

cat > "$unit_dir/lan-pulse-listener.service" <<EOF
[Unit]
Description=LAN Pulse persistent agent listener
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
EnvironmentFile="$config_dir/listener.env"
ExecStart="$listener"
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now lan-pulse-listener.service
echo "LAN Pulse listener installed and started as a user service."
echo "Status: systemctl --user status lan-pulse-listener.service"
