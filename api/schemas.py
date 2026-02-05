"""Pydantic models for API validation."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# Event types
EventName = Literal["session_start", "level_end", "purchase", "admin_ban"]


class EventPayloadBase(BaseModel):
    """Base payload for all events."""

    pass


class SessionStartPayload(EventPayloadBase):
    """Payload for session_start event."""

    device_type: str = Field(..., description="Device type (mobile, desktop, console)")
    os: str = Field(..., description="Operating system")
    app_version: str = Field(..., description="Application version")


class LevelEndPayload(EventPayloadBase):
    """Payload for level_end event."""

    level_id: int = Field(..., ge=1, description="Level identifier")
    duration_seconds: float = Field(..., ge=0, description="Time to complete level")
    score: int = Field(..., ge=0, description="Score achieved")
    stars: int = Field(..., ge=0, le=3, description="Stars earned (0-3)")


class PurchasePayload(EventPayloadBase):
    """Payload for purchase event."""

    item_id: str = Field(..., description="Purchased item identifier")
    amount: float = Field(..., gt=0, description="Purchase amount")
    currency: str = Field(default="USD", description="Currency code")


class AdminBanPayload(EventPayloadBase):
    """Payload for admin_ban event."""

    banned_user_id: str = Field(..., description="The user being banned")
    reason: str = Field(..., description="Reason for the ban")
    admin_id: str = Field(default="system", description="Admin who issued the ban")


class EventCreate(BaseModel):
    """Request model for creating an event."""

    event_time: datetime = Field(default_factory=datetime.utcnow)
    user_id: str = Field(..., min_length=1, max_length=255)
    session_id: str = Field(..., min_length=1, max_length=255)
    event_name: EventName = Field(...)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("payload", mode="before")
    @classmethod
    def validate_payload(cls, v: Any) -> dict[str, Any]:
        """Ensure payload is a valid dictionary."""
        if v is None:
            return {}
        if not isinstance(v, dict):
            raise ValueError("Payload must be a dictionary")
        return v


class EventResponse(BaseModel):
    """Response model for an event."""

    id: UUID
    event_time: datetime
    user_id: str
    session_id: str
    event_name: EventName
    payload: dict[str, Any]
    is_suspicious: bool
    suspicion_reason: str | None
    ingested_at: datetime

    class Config:
        """Pydantic config."""

        from_attributes = True


class WatchdogResult(BaseModel):
    """Result from watchdog analysis."""

    is_suspicious: bool
    reasons: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    database: str = "connected"
    version: str = "1.0.0"


class DailyStatsResponse(BaseModel):
    """Response model for daily statistics."""

    date: datetime
    dau: int
    d1_retention_rate: float
    total_revenue: float
    suspicious_user_count: int
