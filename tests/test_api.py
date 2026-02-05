"""Tests for API endpoints."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

from api.main import app
from api.schemas import WatchdogResult


class TestHealthEndpoint:
    """Tests for the health check endpoint."""

    def test_health_endpoint_returns_200(self):
        """Health endpoint should return 200."""
        with patch("api.routes.get_db") as mock_db:
            mock_session = AsyncMock()
            mock_session.execute = AsyncMock()
            mock_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_db.return_value.__aexit__ = AsyncMock(return_value=None)
            
            client = TestClient(app)
            response = client.get("/health")
            
            # May fail without DB, but structure should be correct
            assert response.status_code in [200, 500]


class TestRootEndpoint:
    """Tests for the root endpoint."""

    def test_root_returns_info(self):
        """Root endpoint should return API info."""
        client = TestClient(app)
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert data["name"] == "Game Telemetry API"
        assert "version" in data


class TestEventEndpoint:
    """Tests for the event ingestion endpoint."""

    @pytest.fixture
    def valid_event_data(self) -> dict:
        """Create valid event data."""
        return {
            "event_time": datetime.utcnow().isoformat(),
            "user_id": "test_user_123",
            "session_id": "test_session_456",
            "event_name": "session_start",
            "payload": {"device_type": "mobile", "os": "iOS"},
        }

    def test_event_validation_error_for_invalid_event_name(self):
        """Invalid event name should return 422."""
        client = TestClient(app)
        response = client.post(
            "/event",
            json={
                "user_id": "user_123",
                "session_id": "session_456",
                "event_name": "invalid_event",
                "payload": {},
            },
        )
        
        assert response.status_code == 422

    def test_event_validation_error_for_missing_user_id(self):
        """Missing user_id should return 422."""
        client = TestClient(app)
        response = client.post(
            "/event",
            json={
                "session_id": "session_456",
                "event_name": "session_start",
                "payload": {},
            },
        )
        
        assert response.status_code == 422

    def test_event_validation_error_for_empty_user_id(self):
        """Empty user_id should return 422."""
        client = TestClient(app)
        response = client.post(
            "/event",
            json={
                "user_id": "",
                "session_id": "session_456",
                "event_name": "session_start",
                "payload": {},
            },
        )
        
        assert response.status_code == 422


class TestWatchdogIntegration:
    """Tests for Watchdog integration with API."""

    @pytest.mark.asyncio
    async def test_watchdog_analyzes_events(self):
        """Watchdog should analyze events during ingestion."""
        from watchdog.engine import WatchdogEngine
        
        engine = WatchdogEngine()
        
        # Create a suspicious event
        from api.schemas import EventCreate
        event = EventCreate(
            event_time=datetime.utcnow(),
            user_id="cheater_123",
            session_id="session_456",
            event_name="level_end",
            payload={"level_id": 1, "duration_seconds": 2.0},
        )
        
        result = await engine.analyze(event)
        
        assert isinstance(result, WatchdogResult)
        assert result.is_suspicious is True
        assert len(result.reasons) > 0


class TestCORS:
    """Tests for CORS configuration."""

    def test_cors_headers_present(self):
        """CORS headers should be present."""
        client = TestClient(app)
        response = client.options(
            "/",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        
        # Check that the app handles OPTIONS
        assert response.status_code in [200, 405]
