from lan_pulse.mcp_bridge import mcp


def test_mcp_bridge_server_is_registered():
    assert mcp is not None
