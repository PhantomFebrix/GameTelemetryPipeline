"""Tests for Watchdog rules and engine."""

import pytest
from datetime import datetime

from api.schemas import EventCreate, WatchdogResult
from watchdog.engine import WatchdogEngine
from watchdog.rules.duration_rule import SpeedhackRule
from watchdog.rules.purchase_spike_rule import WhaleRule


class TestSpeedhackRule:
    """Tests for the speedhack detection rule."""

    @pytest.fixture
    def rule(self) -> SpeedhackRule:
        """Create a SpeedhackRule instance."""
        return SpeedhackRule()

    @pytest.mark.asyncio
    async def test_normal_level_duration_not_flagged(self, rule: SpeedhackRule):
        """Normal level duration should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 30.5, "score": 1000},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False
        assert reason is None

    @pytest.mark.asyncio
    async def test_fast_level_duration_flagged(self, rule: SpeedhackRule):
        """Very fast level completion should be flagged as speedhack."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="cheater_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 2.5, "score": 10000},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is True
        assert reason is not None
        assert "2.50s" in reason

    @pytest.mark.asyncio
    async def test_non_level_event_ignored(self, rule: SpeedhackRule):
        """Non-level_end events should be ignored."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="session_start",
            payload={"device_type": "mobile"},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False
        assert reason is None

    @pytest.mark.asyncio
    async def test_missing_duration_not_flagged(self, rule: SpeedhackRule):
        """Events without duration should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "score": 1000},  # No duration
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False

    @pytest.mark.asyncio
    async def test_boundary_duration_not_flagged(self, rule: SpeedhackRule):
        """Duration exactly at threshold should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 5.0, "score": 1000},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False


class TestWhaleRule:
    """Tests for the whale/fraud detection rule."""

    @pytest.fixture
    def rule(self) -> WhaleRule:
        """Create a WhaleRule instance."""
        return WhaleRule()

    @pytest.mark.asyncio
    async def test_normal_purchase_not_flagged(self, rule: WhaleRule):
        """Normal purchase amount should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="purchase",
            payload={"item_id": "gem_pack", "amount": 9.99, "currency": "USD"},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False
        assert reason is None

    @pytest.mark.asyncio
    async def test_large_purchase_flagged(self, rule: WhaleRule):
        """Very large purchase should be flagged as whale/fraud."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="whale_123",
            session_id="session_456",
            event_name="purchase",
            payload={"item_id": "mega_pack", "amount": 2500.00, "currency": "USD"},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is True
        assert reason is not None
        assert "2500.00" in reason

    @pytest.mark.asyncio
    async def test_non_purchase_event_ignored(self, rule: WhaleRule):
        """Non-purchase events should be ignored."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 30},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False
        assert reason is None

    @pytest.mark.asyncio
    async def test_boundary_amount_not_flagged(self, rule: WhaleRule):
        """Amount exactly at threshold should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="purchase",
            payload={"item_id": "big_pack", "amount": 1000.00, "currency": "USD"},
        )
        
        is_suspicious, reason = await rule.evaluate(event)
        
        assert is_suspicious is False


class TestWatchdogEngine:
    """Tests for the Watchdog engine."""

    @pytest.fixture
    def engine(self) -> WatchdogEngine:
        """Create a WatchdogEngine instance."""
        return WatchdogEngine()

    @pytest.mark.asyncio
    async def test_engine_has_rules(self, engine: WatchdogEngine):
        """Engine should have registered rules."""
        assert len(engine._rules) >= 2

    @pytest.mark.asyncio
    async def test_clean_event_not_flagged(self, engine: WatchdogEngine):
        """Clean event should not be flagged."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="user_123",
            session_id="session_456",
            event_name="session_start",
            payload={"device_type": "mobile"},
        )
        
        result = await engine.analyze(event)
        
        assert isinstance(result, WatchdogResult)
        assert result.is_suspicious is False
        assert len(result.reasons) == 0

    @pytest.mark.asyncio
    async def test_suspicious_event_flagged(self, engine: WatchdogEngine):
        """Suspicious event should be flagged with reasons."""
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="cheater_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 1.5, "score": 10000},
        )
        
        result = await engine.analyze(event)
        
        assert result.is_suspicious is True
        assert len(result.reasons) > 0
        assert any("SPEEDHACK" in reason for reason in result.reasons)
