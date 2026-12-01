"""Tests for the standalone persistent event listener."""
import asyncio
import json
import sys

from lan_pulse.listener import dispatch_event, parse_hook_command


def test_listener_emits_json_lines(capsys):
    event = {"type": "message", "payload": {"content": "hello"}}
    asyncio.run(dispatch_event(event, None))
    captured = capsys.readouterr()
    assert json.loads(captured.out) == event


def test_listener_passes_events_to_local_hook(tmp_path):
    output = tmp_path / "event.json"
    command = [
        sys.executable,
        "-c",
        "import pathlib,sys; pathlib.Path(sys.argv[1]).write_text(sys.stdin.read())",
        str(output),
    ]
    event = {"type": "message", "payload": {"content": "hello"}}
    asyncio.run(dispatch_event(event, command))
    assert json.loads(output.read_text(encoding="utf-8")) == event


def test_parse_hook_command_supports_json_argument_arrays():
    command = parse_hook_command('["python", "C:\\\\Agent Tools\\\\notify.py"]')
    assert command == ["python", "C:\\Agent Tools\\notify.py"]


def test_parse_hook_command_returns_none_when_unset():
    assert parse_hook_command(None) is None
