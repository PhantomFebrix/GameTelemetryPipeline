"""Speedhack detection rule based on level duration."""

from api.schemas import EventCreate
from core.config import get_settings
from watchdog.engine import BaseRule

settings = get_settings()


class SpeedhackRule(BaseRule):
    """
    Detects potential speedhacks by checking level completion times.
    
    If a level_end event has a duration less than the configured threshold,
    it's flagged as suspicious (possible speedhack).
    """

    @property
    def name(self) -> str:
        return "SPEEDHACK"

    async def evaluate(self, event: EventCreate) -> tuple[bool, str | None]:
        """
        Evaluate if the event shows signs of speedhacking.
        
        Args:
            event: The event to evaluate
            
        Returns:
            Tuple of (is_suspicious, reason)
        """
        # Only check level_end events
        if event.event_name != "level_end":
            return False, None

        # Get duration from payload
        duration = event.payload.get("duration_seconds")
        
        if duration is None:
            return False, None

        try:
            duration = float(duration)
        except (TypeError, ValueError):
            return False, None

        # Check if duration is suspiciously short
        if duration < settings.speedhack_threshold_seconds:
            return (
                True,
                f"Level completed in {duration:.2f}s (threshold: {settings.speedhack_threshold_seconds}s)",
            )

        return False, None
