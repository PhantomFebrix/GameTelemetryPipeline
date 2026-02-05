"""MCP tools for AI agent interaction with the telemetry database."""

import json
import logging
from datetime import datetime
from typing import Any
from uuid import uuid4

import asyncpg

from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Parse database URL for asyncpg (needs plain postgresql:// not postgresql+asyncpg://)
DB_URL = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")


async def get_connection() -> asyncpg.Connection:
    """Get a database connection."""
    return await asyncpg.connect(DB_URL)


async def query_database(sql_query: str) -> dict[str, Any]:
    """
    Execute a read-only SQL query on the database.
    
    This tool allows the AI to dynamically analyze data by running
    custom SQL queries. Only SELECT statements are allowed.
    
    Args:
        sql_query: The SQL query to execute (must be SELECT only)
        
    Returns:
        Dictionary with query results or error message
    """
    # Validate query is read-only
    query_upper = sql_query.strip().upper()
    if not query_upper.startswith("SELECT"):
        return {
            "success": False,
            "error": "Only SELECT queries are allowed for safety",
            "query": sql_query,
        }

    # Check for dangerous keywords
    dangerous_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE"]
    for keyword in dangerous_keywords:
        if keyword in query_upper:
            return {
                "success": False,
                "error": f"Query contains forbidden keyword: {keyword}",
                "query": sql_query,
            }

    try:
        conn = await get_connection()
        try:
            # Execute query with timeout
            rows = await conn.fetch(sql_query, timeout=30)
            
            # Convert to list of dicts with JSON-serializable values
            results = []
            for row in rows:
                row_dict = dict(row)
                for key, value in row_dict.items():
                    if isinstance(value, datetime):
                        row_dict[key] = value.isoformat()
                    elif isinstance(value, (bytes, bytearray)):
                        row_dict[key] = value.hex()
                results.append(row_dict)

            return {
                "success": True,
                "row_count": len(results),
                "results": results[:100],  # Limit to 100 rows
                "query": sql_query,
            }
        finally:
            await conn.close()

    except Exception as e:
        logger.error(f"Query failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "query": sql_query,
        }


async def get_suspicious_users(limit: int = 20) -> dict[str, Any]:
    """
    Get the latest users flagged by the Watchdog service.
    
    Returns a list of suspicious users with their event details
    and the reasons for being flagged.
    
    Args:
        limit: Maximum number of users to return (default: 20)
        
    Returns:
        Dictionary with suspicious user information
    """
    try:
        conn = await get_connection()
        try:
            query = """
                SELECT DISTINCT ON (user_id)
                    user_id,
                    session_id,
                    event_name,
                    suspicion_reason,
                    payload,
                    event_time,
                    ingested_at
                FROM events_raw
                WHERE is_suspicious = TRUE
                ORDER BY user_id, ingested_at DESC
                LIMIT $1
            """
            rows = await conn.fetch(query, limit)

            users = []
            for row in rows:
                users.append({
                    "user_id": row["user_id"],
                    "session_id": row["session_id"],
                    "last_suspicious_event": row["event_name"],
                    "suspicion_reason": row["suspicion_reason"],
                    "payload": json.loads(row["payload"]) if isinstance(row["payload"], str) else dict(row["payload"]),
                    "event_time": row["event_time"].isoformat(),
                    "flagged_at": row["ingested_at"].isoformat(),
                })

            return {
                "success": True,
                "count": len(users),
                "suspicious_users": users,
            }
        finally:
            await conn.close()

    except Exception as e:
        logger.error(f"Failed to get suspicious users: {e}")
        return {
            "success": False,
            "error": str(e),
        }


async def ban_user(user_id: str, reason: str) -> dict[str, Any]:
    """
    Ban a user by inserting an admin_ban event.
    
    This creates a new event in events_raw with event_name='admin_ban'
    to mark the user as banned.
    
    Args:
        user_id: The user ID to ban
        reason: The reason for the ban
        
    Returns:
        Dictionary with ban result
    """
    if not user_id or not user_id.strip():
        return {
            "success": False,
            "error": "user_id is required",
        }

    if not reason or not reason.strip():
        return {
            "success": False,
            "error": "reason is required",
        }

    try:
        conn = await get_connection()
        try:
            # Create ban event
            event_id = str(uuid4())
            now = datetime.utcnow()
            
            payload = json.dumps({
                "banned_user_id": user_id,
                "reason": reason,
                "admin_id": "mcp_agent",
            })

            query = """
                INSERT INTO events_raw (
                    id, event_time, user_id, session_id, event_name,
                    payload, is_suspicious, suspicion_reason, ingested_at
                )
                VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9)
                RETURNING id
            """
            
            result = await conn.fetchrow(
                query,
                uuid4(),
                now,
                user_id,
                f"ban_session_{uuid4().hex[:8]}",
                "admin_ban",
                payload,
                False,
                None,
                now,
            )

            return {
                "success": True,
                "message": f"User {user_id} has been banned",
                "event_id": str(result["id"]),
                "reason": reason,
                "banned_at": now.isoformat(),
            }
        finally:
            await conn.close()

    except Exception as e:
        logger.error(f"Failed to ban user: {e}")
        return {
            "success": False,
            "error": str(e),
        }


async def get_daily_stats(days: int = 7) -> dict[str, Any]:
    """
    Get daily statistics for the specified number of days.
    
    Args:
        days: Number of days to retrieve (default: 7)
        
    Returns:
        Dictionary with daily statistics
    """
    try:
        conn = await get_connection()
        try:
            query = """
                SELECT date, dau, d1_retention_rate, total_revenue, suspicious_user_count
                FROM daily_stats
                ORDER BY date DESC
                LIMIT $1
            """
            rows = await conn.fetch(query, days)

            stats = []
            for row in rows:
                stats.append({
                    "date": row["date"].isoformat(),
                    "dau": row["dau"],
                    "d1_retention_rate": float(row["d1_retention_rate"]),
                    "total_revenue": float(row["total_revenue"]),
                    "suspicious_user_count": row["suspicious_user_count"],
                })

            return {
                "success": True,
                "count": len(stats),
                "daily_stats": stats,
            }
        finally:
            await conn.close()

    except Exception as e:
        logger.error(f"Failed to get daily stats: {e}")
        return {
            "success": False,
            "error": str(e),
        }
