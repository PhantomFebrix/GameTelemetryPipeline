"""User personas for realistic data generation."""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4


@dataclass
class GeneratedEvent:
    """Represents a generated event."""

    event_time: datetime
    user_id: str
    session_id: str
    event_name: str
    payload: dict[str, Any]


class BasePersona(ABC):
    """Abstract base class for user personas."""

    def __init__(self, user_id: str | None = None) -> None:
        self.user_id = user_id or f"user_{uuid4().hex[:8]}"
        self.session_id = f"session_{uuid4().hex[:8]}"
        self.current_level = 1
        self.session_start_time = datetime.utcnow()

    @property
    @abstractmethod
    def persona_type(self) -> str:
        """Return the persona type name."""
        pass

    @abstractmethod
    def generate_level_duration(self) -> float:
        """Generate level completion duration in seconds."""
        pass

    @abstractmethod
    def generate_purchase_amount(self) -> float | None:
        """Generate purchase amount, or None if no purchase."""
        pass

    @abstractmethod
    def purchase_probability(self) -> float:
        """Probability of making a purchase after a level."""
        pass

    def generate_session_events(self, num_levels: int = 5) -> list[GeneratedEvent]:
        """
        Generate a complete session of events.
        
        Args:
            num_levels: Number of levels to play in the session
            
        Returns:
            List of generated events
        """
        events: list[GeneratedEvent] = []
        current_time = self.session_start_time

        # Session start event
        events.append(
            GeneratedEvent(
                event_time=current_time,
                user_id=self.user_id,
                session_id=self.session_id,
                event_name="session_start",
                payload={
                    "device_type": random.choice(["mobile", "desktop", "tablet"]),
                    "os": random.choice(["iOS", "Android", "Windows", "macOS"]),
                    "app_version": "1.2.3",
                },
            )
        )

        # Level events
        for _ in range(num_levels):
            duration = self.generate_level_duration()
            current_time += timedelta(seconds=duration)

            # Level end event
            events.append(
                GeneratedEvent(
                    event_time=current_time,
                    user_id=self.user_id,
                    session_id=self.session_id,
                    event_name="level_end",
                    payload={
                        "level_id": self.current_level,
                        "duration_seconds": round(duration, 2),
                        "score": random.randint(100, 10000),
                        "stars": min(3, max(0, int(duration / 20))),
                    },
                )
            )

            # Possible purchase
            if random.random() < self.purchase_probability():
                amount = self.generate_purchase_amount()
                if amount is not None:
                    current_time += timedelta(seconds=random.uniform(5, 30))
                    events.append(
                        GeneratedEvent(
                            event_time=current_time,
                            user_id=self.user_id,
                            session_id=self.session_id,
                            event_name="purchase",
                            payload={
                                "item_id": f"item_{random.randint(100, 999)}",
                                "amount": round(amount, 2),
                                "currency": "USD",
                            },
                        )
                    )

            self.current_level += 1
            current_time += timedelta(seconds=random.uniform(2, 10))

        return events


class CasualUser(BasePersona):
    """
    Casual user persona with normal gameplay patterns.
    
    Characteristics:
    - Normal level durations (20-60 seconds)
    - Occasional small purchases
    - Moderate progression
    """

    @property
    def persona_type(self) -> str:
        return "casual"

    def generate_level_duration(self) -> float:
        """Generate normal level duration (20-60 seconds)."""
        return random.gauss(40, 10)  # Mean 40s, std 10s

    def generate_purchase_amount(self) -> float | None:
        """Generate small purchase (1-50 USD)."""
        return random.uniform(0.99, 49.99)

    def purchase_probability(self) -> float:
        """Low probability of purchasing (10%)."""
        return 0.1


class HardcoreGamer(BasePersona):
    """
    Hardcore gamer persona with skilled gameplay.
    
    Characteristics:
    - Faster level completions (15-35 seconds) - but still legitimate
    - Regular moderate purchases
    - Fast progression
    """

    @property
    def persona_type(self) -> str:
        return "hardcore"

    def generate_level_duration(self) -> float:
        """Generate faster but legitimate durations (15-35 seconds)."""
        return random.gauss(25, 5)  # Mean 25s, std 5s

    def generate_purchase_amount(self) -> float | None:
        """Generate moderate purchases (10-200 USD)."""
        return random.uniform(9.99, 199.99)

    def purchase_probability(self) -> float:
        """Higher probability of purchasing (25%)."""
        return 0.25


class Cheater(BasePersona):
    """
    Cheater persona with suspicious patterns.
    
    Characteristics:
    - Extremely short level durations (<4 seconds) - SUSPICIOUS
    - Very rapid progression
    """

    @property
    def persona_type(self) -> str:
        return "cheater"

    def generate_level_duration(self) -> float:
        """Generate suspiciously short durations (<4 seconds)."""
        return random.uniform(0.5, 3.9)  # Always under 4 seconds

    def generate_purchase_amount(self) -> float | None:
        """Cheaters typically don't purchase."""
        return None

    def purchase_probability(self) -> float:
        """Very low probability (2%)."""
        return 0.02


class Whale(BasePersona):
    """
    Whale persona - big spender with potential fraud indicators.
    
    Characteristics:
    - Normal gameplay
    - Very large purchases (>1000 USD) - SUSPICIOUS
    """

    @property
    def persona_type(self) -> str:
        return "whale"

    def generate_level_duration(self) -> float:
        """Generate normal durations."""
        return random.gauss(35, 8)

    def generate_purchase_amount(self) -> float | None:
        """Generate very large purchases (500-5000 USD)."""
        return random.uniform(500, 5000)

    def purchase_probability(self) -> float:
        """Very high purchase probability (60%)."""
        return 0.6


def create_persona(persona_type: str, user_id: str | None = None) -> BasePersona:
    """Factory function to create personas."""
    personas = {
        "casual": CasualUser,
        "hardcore": HardcoreGamer,
        "cheater": Cheater,
        "whale": Whale,
    }
    
    persona_class = personas.get(persona_type, CasualUser)
    return persona_class(user_id)


def create_random_persona(
    cheater_ratio: float = 0.1,
    whale_ratio: float = 0.05,
    user_id: str | None = None,
) -> BasePersona:
    """Create a random persona based on configured ratios."""
    roll = random.random()
    
    if roll < cheater_ratio:
        return Cheater(user_id)
    elif roll < cheater_ratio + whale_ratio:
        return Whale(user_id)
    elif roll < cheater_ratio + whale_ratio + 0.3:
        return HardcoreGamer(user_id)
    else:
        return CasualUser(user_id)
