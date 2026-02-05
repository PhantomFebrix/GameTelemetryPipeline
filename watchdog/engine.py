"""Watchdog Rule Engine for anomaly detection."""

import logging
from abc import ABC, abstractmethod
from typing import Any

from api.schemas import EventCreate, WatchdogResult
from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class BaseRule(ABC):
    """Abstract base class for watchdog rules."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the rule name."""
        pass

    @abstractmethod
    async def evaluate(self, event: EventCreate) -> tuple[bool, str | None]:
        """
        Evaluate the rule against an event.
        
        Returns:
            Tuple of (is_suspicious, reason)
        """
        pass


class WatchdogEngine:
    """
    Rule engine for evaluating events against anomaly detection rules.
    
    Uses a registry pattern to allow dynamic rule addition.
    """

    def __init__(self) -> None:
        """Initialize the watchdog engine with registered rules."""
        self._rules: list[BaseRule] = []
        self._register_default_rules()

    def _register_default_rules(self) -> None:
        """Register the default set of rules."""
        from watchdog.rules.duration_rule import SpeedhackRule
        from watchdog.rules.purchase_spike_rule import WhaleRule

        self.register_rule(SpeedhackRule())
        self.register_rule(WhaleRule())
        logger.info(f"Registered {len(self._rules)} watchdog rules")

    def register_rule(self, rule: BaseRule) -> None:
        """Register a new rule with the engine."""
        self._rules.append(rule)
        logger.debug(f"Registered rule: {rule.name}")

    async def analyze(self, event: EventCreate) -> WatchdogResult:
        """
        Analyze an event against all registered rules.
        
        Returns:
            WatchdogResult with aggregated analysis
        """
        reasons: list[str] = []

        for rule in self._rules:
            try:
                is_suspicious, reason = await rule.evaluate(event)
                if is_suspicious and reason:
                    reasons.append(f"[{rule.name}] {reason}")
                    await self._send_alert(event, rule.name, reason)
            except Exception as e:
                logger.error(f"Rule {rule.name} failed: {e}")

        return WatchdogResult(
            is_suspicious=len(reasons) > 0,
            reasons=reasons,
        )

    async def _send_alert(
        self, event: EventCreate, rule_name: str, reason: str
    ) -> None:
        """
        Send an alert when suspicious activity is detected.
        
        Currently simulates a Discord webhook alert.
        """
        alert_message = {
            "rule": rule_name,
            "user_id": event.user_id,
            "session_id": event.session_id,
            "event_name": event.event_name,
            "reason": reason,
            "payload": event.payload,
        }

        # Simulate Discord webhook
        if settings.discord_webhook_url:
            logger.info(f"[DISCORD WEBHOOK] Sending alert to {settings.discord_webhook_url}")
        
        logger.warning(f"🚨 ALERT: Suspicious activity detected - {alert_message}")
