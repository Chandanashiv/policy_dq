"""Unit tests for mcp_client.py using MockTransport (no live server required)."""

from __future__ import annotations

import pytest

from policy_dq.mcp_client import MCPClient, MockTransport
from policy_dq.models import Policy, Severity

VALID_POLICY_DICT = {
    "name": "test-policy",
    "rules": [
        {"name": "id_required", "field": "id", "type": "required", "severity": "error"},
        {
            "name": "age_range",
            "field": "age",
            "type": "range",
            "params": {"min": 0, "max": 150},
        },
    ],
}


def test_fetch_policy_success():
    """Req 4.1, 4.2: successful fetch returns a valid Policy."""
    transport = MockTransport({"get_policy": VALID_POLICY_DICT})
    client = MCPClient(transport=transport)
    policy = client.fetch_policy("my-policy")
    assert isinstance(policy, Policy)
    assert policy.name == "test-policy"
    assert len(policy.rules) == 2
    assert policy.rules[0].name == "id_required"
    assert policy.rules[0].severity == Severity.error


def test_fetch_policy_severity_default():
    """Req 4.6, 3.6: missing severity in returned rule defaults to warning."""
    policy_dict = {
        "name": "p",
        "rules": [{"name": "r", "field": "x", "type": "required"}],
    }
    transport = MockTransport({"get_policy": policy_dict})
    client = MCPClient(transport=transport)
    policy = client.fetch_policy("p")
    assert policy.rules[0].severity == Severity.warning


def test_fetch_policy_connection_error():
    """Req 4.3: ConnectionError propagated when transport raises it."""
    transport = MockTransport({"get_policy": ConnectionError("server refused")})
    client = MCPClient(transport=transport)
    with pytest.raises(ConnectionError, match="server refused"):
        client.fetch_policy("my-policy")


def test_fetch_policy_runtime_error():
    """Req 4.4: RuntimeError propagated when transport raises it."""
    transport = MockTransport({"get_policy": RuntimeError("tool not found")})
    client = MCPClient(transport=transport)
    with pytest.raises(RuntimeError, match="tool not found"):
        client.fetch_policy("my-policy")


def test_fetch_policy_schema_validation_error():
    """Req 4.6: ValueError raised when returned policy fails schema validation."""
    bad_policy = {"rules": [{"name": "r", "field": "x", "type": "required"}]}
    # Missing top-level 'name' — Pydantic will reject this
    transport = MockTransport({"get_policy": bad_policy})
    client = MCPClient(transport=transport)
    with pytest.raises(ValueError):
        client.fetch_policy("bad-source")


def test_fetch_policy_unrecognised_rule_type():
    """Req 4.6, 20.4: unrecognised rule type in server response raises ValueError."""
    bad_policy = {
        "name": "p",
        "rules": [{"name": "r", "field": "x", "type": "nonexistent_type"}],
    }
    transport = MockTransport({"get_policy": bad_policy})
    client = MCPClient(transport=transport)
    with pytest.raises(ValueError, match="nonexistent_type"):
        client.fetch_policy("bad-source")


def test_fetch_policy_invalid_regex_in_response():
    """Req 4.6: invalid regex pattern in server response raises ValueError."""
    bad_policy = {
        "name": "p",
        "rules": [
            {"name": "r", "field": "email", "type": "regex", "params": {"pattern": "["}}
        ],
    }
    transport = MockTransport({"get_policy": bad_policy})
    client = MCPClient(transport=transport)
    with pytest.raises(ValueError, match="\\["):
        client.fetch_policy("bad-source")


def test_mock_transport_missing_tool():
    """MockTransport raises RuntimeError for unconfigured tool names."""
    transport = MockTransport({})
    with pytest.raises(RuntimeError, match="no response configured"):
        transport.call_tool("get_policy", {"id": "x"})
