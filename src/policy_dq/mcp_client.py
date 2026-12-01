"""MCP client with pluggable transport layer for policy retrieval."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from pydantic import ValidationError

from policy_dq.models import Policy
from policy_dq.rule_loader import (
    _validate_cross_field_expression,
    _validate_regex_pattern,
    _validate_rule_type,
)


class Transport(ABC):
    """Abstract transport â€” defines the single call_tool contract."""

    @abstractmethod
    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a named tool on the remote end and return its response dict.

        Raises:
            ConnectionError: if the transport cannot reach the server.
            RuntimeError: if the server returns an error payload.
        """


class MockTransport(Transport):
    """In-process transport that returns pre-configured responses.

    Pass a dict mapping tool_name â†’ response.  If the value is an exception
    instance, calling that tool will raise it instead of returning a response.

    Example::

        t = MockTransport({"get_policy": {"name": "p", "rules": []}})
        t = MockTransport({"get_policy": ConnectionError("refused")})
    """

    def __init__(self, responses: dict[str, Any]) -> None:
        self._responses = responses

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if tool_name not in self._responses:
            raise RuntimeError(
                f"MockTransport: no response configured for tool '{tool_name}'"
            )
        response = self._responses[tool_name]
        if isinstance(response, BaseException):
            raise response
        return response


class StdioTransport(Transport):
    """Transport that launches an MCP server subprocess and communicates over stdio.

    Uses the ``mcp`` Python SDK.  The server process is started on the first
    call to ``call_tool`` and torn down afterwards via asyncio.
    """

    def __init__(self, server_command: list[str]) -> None:
        self._server_command = server_command

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Synchronously call a tool on the MCP server subprocess."""
        return asyncio.run(self._async_call_tool(tool_name, arguments))

    async def _async_call_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        server_params = StdioServerParameters(
            command=self._server_command[0],
            args=self._server_command[1:],
        )
        try:
            async with (
                stdio_client(server_params) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
                # MCP SDK returns a CallToolResult; extract the content
                if hasattr(result, "isError") and result.isError:
                    error_text = (
                        result.content[0].text
                        if result.content
                        else "Unknown server error"
                    )
                    raise RuntimeError(f"MCP server error: {error_text}")
                # Content is a list of TextContent/etc.; join text parts
                if hasattr(result, "content") and result.content:
                    import json

                    text = result.content[0].text
                    return json.loads(text)
                return {}
        except (OSError, ConnectionRefusedError) as exc:
            raise ConnectionError(
                f"Could not connect to MCP server '{self._server_command}': {exc}"
            ) from exc


def _validate_policy_dict(raw: dict[str, Any], source_id: str) -> Policy:
    """Apply the same rule-level validation as rule_loader, then Pydantic-validate.

    Raises ValueError for schema violations, unrecognised rule types,
    invalid regex patterns, or invalid cross_field expressions.
    """
    for rule_dict in raw.get("rules", []):
        if not isinstance(rule_dict, dict):
            continue
        _validate_rule_type(rule_dict)
        _validate_regex_pattern(rule_dict)
        _validate_cross_field_expression(rule_dict)

    try:
        return Policy.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = " -> ".join(str(l) for l in first["loc"])
        raise ValueError(
            f"Policy from MCP source '{source_id}' failed validation at '{loc}': "
            f"{first['msg']}"
        ) from exc


class MCPClient:
    """High-level client for fetching policies from an MCP server."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def fetch_policy(self, source_id: str) -> Policy:
        """Fetch and deserialise a Policy from the MCP server.

        Args:
            source_id: Identifier passed to the ``get_policy`` tool.

        Returns:
            A validated Policy object.

        Raises:
            ConnectionError: if the transport cannot reach the server.
            RuntimeError: if the server returns an error response.
            ValueError: if the returned policy fails schema validation.
        """
        raw = self._transport.call_tool("get_policy", {"id": source_id})
        return _validate_policy_dict(raw, source_id)
