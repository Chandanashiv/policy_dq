import sys
from pathlib import Path

from policy_dq.mcp_client import MCPClient, StdioTransport


def test_real_mcp_stdio_policy_retrieval():
    """Verify policy retrieval from a real MCP server over stdio."""
    server_script = Path(__file__).parent / "fixtures" / "mcp_policy_server.py"

    transport = StdioTransport(
        [
            sys.executable,
            str(server_script.resolve()),
        ]
    )

    client = MCPClient(transport=transport)
    policy = client.fetch_policy("customer-policy")

    assert policy.name == "mcp-customer-policy"
    assert len(policy.rules) == 2
    assert policy.rules[0].name == "customer_id_required"
    assert policy.rules[1].name == "age_range"
