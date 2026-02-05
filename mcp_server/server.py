"""MCP Server for Game Telemetry AI Agent Interface."""

import asyncio
import logging
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from mcp_server.tools import (
    query_database,
    get_suspicious_users,
    ban_user,
    get_daily_stats,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create MCP server
server = Server("game-telemetry-mcp")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available tools for the AI agent."""
    return [
        Tool(
            name="query_database",
            description=(
                "Execute a read-only SQL query on the game telemetry PostgreSQL database. "
                "Only SELECT statements are allowed. Use this to analyze player behavior, "
                "find patterns, investigate suspicious activity, or generate reports. "
                "Available tables: events_raw (telemetry events), daily_stats (aggregated metrics), "
                "etl_state (ETL job state). The events_raw table has columns: id, event_time, "
                "user_id, session_id, event_name, payload (JSONB), is_suspicious, suspicion_reason, ingested_at."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql_query": {
                        "type": "string",
                        "description": "The SQL SELECT query to execute",
                    },
                },
                "required": ["sql_query"],
            },
        ),
        Tool(
            name="get_suspicious_users",
            description=(
                "Get a list of users who have been flagged by the Watchdog anomaly detection system. "
                "Returns user IDs, the suspicious event details, and the reason for being flagged "
                "(e.g., speedhack, whale fraud). Use this to review potential cheaters or fraudsters."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of suspicious users to return (default: 20)",
                        "default": 20,
                    },
                },
            },
        ),
        Tool(
            name="ban_user",
            description=(
                "Ban a user by creating an admin_ban event in the database. "
                "This marks the user as banned and logs the reason. "
                "Use this after reviewing suspicious activity to take action against cheaters or fraudsters."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "The user ID to ban",
                    },
                    "reason": {
                        "type": "string",
                        "description": "The reason for banning this user",
                    },
                },
                "required": ["user_id", "reason"],
            },
        ),
        Tool(
            name="get_daily_stats",
            description=(
                "Get aggregated daily statistics including DAU (Daily Active Users), "
                "D1 retention rate, total revenue, and count of suspicious users. "
                "Use this for high-level reporting and trend analysis."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days of statistics to retrieve (default: 7)",
                        "default": 7,
                    },
                },
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls from the AI agent."""
    logger.info(f"Tool called: {name} with args: {arguments}")

    try:
        if name == "query_database":
            result = await query_database(arguments.get("sql_query", ""))
        elif name == "get_suspicious_users":
            result = await get_suspicious_users(arguments.get("limit", 20))
        elif name == "ban_user":
            result = await ban_user(
                arguments.get("user_id", ""),
                arguments.get("reason", ""),
            )
        elif name == "get_daily_stats":
            result = await get_daily_stats(arguments.get("days", 7))
        else:
            result = {"error": f"Unknown tool: {name}"}

        import json
        return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

    except Exception as e:
        logger.error(f"Tool {name} failed: {e}")
        import json
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


async def main() -> None:
    """Run the MCP server with stdio transport."""
    logger.info("Starting Game Telemetry MCP Server...")
    
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
