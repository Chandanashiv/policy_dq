import json

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("Policy Test Server")


@mcp.tool()
def get_policy(id: str) -> str:
    """Return a sample data quality policy."""
    policy = {
        "name": "mcp-customer-policy",
        "rules": [
            {
                "name": "customer_id_required",
                "field": "customer_id",
                "type": "required",
                "severity": "error",
            },
            {
                "name": "age_range",
                "field": "age",
                "type": "range",
                "params": {"min": 18, "max": 99},
                "severity": "warning",
            },
        ],
    }
    return json.dumps(policy)


if __name__ == "__main__":
    mcp.run(transport="stdio")
