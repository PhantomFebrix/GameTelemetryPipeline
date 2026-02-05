"""Tests for Pydantic schemas."""

import pytest
from datetime import datetime
from uuid import uuid4

from pydantic import ValidationError

from api.schemas import (
    EventCreate,
    EventResponse,
    SessionStartPayload,
    LevelEndPayload,
    PurchasePayload,
    AdminBanPayload,
    WatchdogResult,
)


class TestEventCreate:
    """Tests for EventCreate schema."""

    def test_valid_event(self):
        """Valid event should be accepted."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 30},
        )
        
        assert event.user_id == "user_123"
        assert event.event_name == "level_end"

    def test_default_event_time(self):
        """Event time should default to now."""
        event = EventCreate(
            user_id="user_123",
            session_id="session_456",
            event_name="session_start",
        )
        
        assert event.event_time is not None
        assert isinstance(event.event_time, datetime)

    def test_empty_payload_allowed(self):
        """Empty payload should be allowed."""
        event = EventCreate(
            user_id="user_123",
            session_id="session_456",
            event_name="session_start",
        )
        
        assert event.payload == {}

    def test_invalid_event_name_rejected(self):
        """Invalid event name should be rejected."""
        with pytest.raises(ValidationError):
            EventCreate(
                user_id="user_123",
                session_id="session_456",
                event_name="invalid_event",
            )

    def test_empty_user_id_rejected(self):
        """Empty user_id should be rejected."""
        with pytest.raises(ValidationError):
            EventCreate(
                user_id="",
                session_id="session_456",
                event_name="session_start",
            )

    def test_empty_session_id_rejected(self):
        """Empty session_id should be rejected."""
        with pytest.raises(ValidationError):
            EventCreate(
                user_id="user_123",
                session_id="",
                event_name="session_start",
            )

    def test_payload_validation(self):
        """Payload should be validated as dict."""
        event = EventCreate(
            user_id="user_123",
            session_id="session_456",
            event_name="purchase",
            payload={"item_id": "gem_pack", "amount": 9.99},
        )
        
        assert isinstance(event.payload, dict)
        assert event.payload["amount"] == 9.99


class TestSessionStartPayload:
    """Tests for SessionStartPayload."""

    def test_valid_payload(self):
        """Valid session start payload."""
        payload = SessionStartPayload(
            device_type="mobile",
            os="iOS",
            app_version="1.2.3",
        )
        
        assert payload.device_type == "mobile"
        assert payload.os == "iOS"

    def test_missing_required_field(self):
        """Missing required field should fail."""
        with pytest.raises(ValidationError):
            SessionStartPayload(
                device_type="mobile",
                os="iOS",
                # Missing app_version
            )


class TestLevelEndPayload:
    """Tests for LevelEndPayload."""

    def test_valid_payload(self):
        """Valid level end payload."""
        payload = LevelEndPayload(
            level_id=1,
            duration_seconds=30.5,
            score=1000,
            stars=3,
        )
        
        assert payload.level_id == 1
        assert payload.stars == 3

    def test_invalid_level_id(self):
        """Level ID must be >= 1."""
        with pytest.raises(ValidationError):
            LevelEndPayload(
                level_id=0,
                duration_seconds=30,
                score=100,
                stars=1,
            )

    def test_invalid_stars(self):
        """Stars must be 0-3."""
        with pytest.raises(ValidationError):
            LevelEndPayload(
                level_id=1,
                duration_seconds=30,
                score=100,
                stars=5,
            )

    def test_negative_duration(self):
        """Negative duration should fail."""
        with pytest.raises(ValidationError):
            LevelEndPayload(
                level_id=1,
                duration_seconds=-5,
                score=100,
                stars=1,
            )


class TestPurchasePayload:
    """Tests for PurchasePayload."""

    def test_valid_payload(self):
        """Valid purchase payload."""
        payload = PurchasePayload(
            item_id="gem_pack",
            amount=9.99,
            currency="USD",
        )
        
        assert payload.amount == 9.99
        assert payload.currency == "USD"

    def test_default_currency(self):
        """Currency should default to USD."""
        payload = PurchasePayload(
            item_id="gem_pack",
            amount=9.99,
        )
        
        assert payload.currency == "USD"

    def test_zero_amount_rejected(self):
        """Zero amount should be rejected."""
        with pytest.raises(ValidationError):
            PurchasePayload(
                item_id="gem_pack",
                amount=0,
            )

    def test_negative_amount_rejected(self):
        """Negative amount should be rejected."""
        with pytest.raises(ValidationError):
            PurchasePayload(
                item_id="gem_pack",
                amount=-5.00,
            )


class TestWatchdogResult:
    """Tests for WatchdogResult."""

    def test_not_suspicious(self):
        """Non-suspicious result."""
        result = WatchdogResult(is_suspicious=False)
        
        assert result.is_suspicious is False
        assert result.reasons == []

    def test_suspicious_with_reasons(self):
        """Suspicious result with reasons."""
        result = WatchdogResult(
            is_suspicious=True,
            reasons=["[SPEEDHACK] Too fast", "[WHALE] Large purchase"],
        )
        
        assert result.is_suspicious is True
        assert len(result.reasons) == 2


class TestEventResponse:
    """Tests for EventResponse."""

    def test_valid_response(self):
        """Valid event response."""
        response = EventResponse(
            id=uuid4(),
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1},
            is_suspicious=False,
            suspicion_reason=None,
            ingested_at=datetime.utcnow(),
        )
        
        assert response.user_id == "user_123"
        assert response.is_suspicious is False

    def test_suspicious_response(self):
        """Suspicious event response."""
        response = EventResponse(
            id=uuid4(),
            event_time=datetime.utcnow(),
            user_id="cheater_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 1.5},
            is_suspicious=True,
            suspicion_reason="[SPEEDHACK] Level completed in 1.50s",
            ingested_at=datetime.utcnow(),
        )
        
        assert response.is_suspicious is True
        assert "SPEEDHACK" in response.suspicion_reason
