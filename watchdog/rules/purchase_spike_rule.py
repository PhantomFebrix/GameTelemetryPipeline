"""Whale/Fraud detection rule based on purchase amounts."""

from api.schemas import EventCreate
from core.config import get_settings
from watchdog.engine import BaseRule

settings = get_settings()


class WhaleRule(BaseRule):
    """
    Detects potential fraudulent purchases by checking transaction amounts.
    
    If a purchase event has an amount greater than the configured threshold,
    it's flagged as suspicious (possible fraud, stolen credit card, etc.).
    """

    @property
    def name(self) -> str:
        return "WHALE_FRAUD"

    async def evaluate(self, event: EventCreate) -> tuple[bool, str | None]:
        """
        Evaluate if the event shows signs of fraudulent purchasing.
        
        Args:
            event: The event to evaluate
            
        Returns:
            Tuple of (is_suspicious, reason)
        """
        # Only check purchase events
        if event.event_name != "purchase":
            return False, None

        # Get amount from payload
        amount = event.payload.get("amount")
        
        if amount is None:
            return False, None

        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return False, None

        # Check if amount exceeds threshold
        if amount > settings.whale_amount_threshold:
            item_id = event.payload.get("item_id", "unknown")
            currency = event.payload.get("currency", "USD")
            return (
                True,
                f"Large purchase detected: {amount:.2f} {currency} for item '{item_id}' "
                f"(threshold: {settings.whale_amount_threshold})",
            )

        return False, None
