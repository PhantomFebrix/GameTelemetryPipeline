"""API routes for event ingestion."""

import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db
from api.schemas import EventCreate, EventResponse, HealthResponse, WatchdogResult
from watchdog.engine import WatchdogEngine

logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize watchdog engine
watchdog = WatchdogEngine()


@router.get("/health", response_model=HealthResponse)
async def health_check(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> HealthResponse:
    """Check API and database health."""
    try:
        await db.execute(text("SELECT 1"))
        return HealthResponse(status="healthy", database="connected")
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return HealthResponse(status="unhealthy", database="disconnected")


@router.post("/event", response_model=EventResponse)
async def ingest_event(
    event: EventCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventResponse:
    """
    Ingest a game telemetry event.
    
    The event is analyzed by the Watchdog service for anomalies
    before being stored in the database.
    """
    # Run watchdog analysis
    watchdog_result: WatchdogResult = await watchdog.analyze(event)

    # Prepare suspicion reason
    suspicion_reason = None
    if watchdog_result.is_suspicious:
        suspicion_reason = "; ".join(watchdog_result.reasons)
        logger.warning(
            f"Suspicious activity detected for user {event.user_id}: {suspicion_reason}"
        )

    # Insert event into database
    query = text("""
        INSERT INTO events_raw (
            event_time, user_id, session_id, event_name, 
            payload, is_suspicious, suspicion_reason, ingested_at
        )
        VALUES (
            :event_time, :user_id, :session_id, :event_name,
            CAST(:payload AS jsonb), :is_suspicious, :suspicion_reason, :ingested_at
        )
        RETURNING id, event_time, user_id, session_id, event_name, 
                  payload, is_suspicious, suspicion_reason, ingested_at
    """)

    try:
        import json
        
        result = await db.execute(
            query,
            {
                "event_time": event.event_time,
                "user_id": event.user_id,
                "session_id": event.session_id,
                "event_name": event.event_name,
                "payload": json.dumps(event.payload),
                "is_suspicious": watchdog_result.is_suspicious,
                "suspicion_reason": suspicion_reason,
                "ingested_at": datetime.utcnow(),
            },
        )
        row = result.fetchone()

        if row is None:
            raise HTTPException(status_code=500, detail="Failed to insert event")

        return EventResponse(
            id=row.id,
            event_time=row.event_time,
            user_id=row.user_id,
            session_id=row.session_id,
            event_name=row.event_name,
            payload=row.payload,
            is_suspicious=row.is_suspicious,
            suspicion_reason=row.suspicion_reason,
            ingested_at=row.ingested_at,
        )

    except Exception as e:
        logger.error(f"Failed to insert event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/events/suspicious", response_model=list[EventResponse])
async def get_suspicious_events(
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 50,
) -> list[EventResponse]:
    """Get the most recent suspicious events."""
    query = text("""
        SELECT id, event_time, user_id, session_id, event_name,
               payload, is_suspicious, suspicion_reason, ingested_at
        FROM events_raw
        WHERE is_suspicious = TRUE
        ORDER BY ingested_at DESC
        LIMIT :limit
    """)

    result = await db.execute(query, {"limit": limit})
    rows = result.fetchall()

    return [
        EventResponse(
            id=row.id,
            event_time=row.event_time,
            user_id=row.user_id,
            session_id=row.session_id,
            event_name=row.event_name,
            payload=row.payload,
            is_suspicious=row.is_suspicious,
            suspicion_reason=row.suspicion_reason,
            ingested_at=row.ingested_at,
        )
        for row in rows
    ]
