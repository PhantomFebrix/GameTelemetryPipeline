"""Main data generator script."""

import argparse
import asyncio
import logging
import random
from datetime import datetime

import httpx

from generator.personas import create_random_persona

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def send_event(
    client: httpx.AsyncClient,
    api_url: str,
    event: dict,
) -> bool:
    """Send a single event to the API."""
    try:
        response = await client.post(
            f"{api_url}/event",
            json=event,
            timeout=10.0,
        )
        if response.status_code == 200:
            result = response.json()
            if result.get("is_suspicious"):
                logger.warning(
                    f"🚨 Suspicious: {event['user_id']} - {result.get('suspicion_reason')}"
                )
            return True
        else:
            logger.error(f"Failed to send event: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error sending event: {e}")
        return False


async def generate_user_session(
    client: httpx.AsyncClient,
    api_url: str,
    cheater_ratio: float = 0.1,
    whale_ratio: float = 0.05,
) -> tuple[int, int]:
    """
    Generate and send a complete user session.
    
    Returns:
        Tuple of (total_events, successful_events)
    """
    persona = create_random_persona(cheater_ratio, whale_ratio)
    num_levels = random.randint(3, 10)
    events = persona.generate_session_events(num_levels)

    logger.info(
        f"Generated {len(events)} events for {persona.persona_type} user {persona.user_id}"
    )

    success_count = 0
    for event in events:
        event_dict = {
            "event_time": event.event_time.isoformat(),
            "user_id": event.user_id,
            "session_id": event.session_id,
            "event_name": event.event_name,
            "payload": event.payload,
        }
        if await send_event(client, api_url, event_dict):
            success_count += 1
        
        # Small delay between events
        await asyncio.sleep(random.uniform(0.05, 0.2))

    return len(events), success_count


async def run_generator(
    api_url: str,
    num_users: int = 10,
    duration_seconds: int = 60,
    cheater_ratio: float = 0.1,
    whale_ratio: float = 0.05,
) -> None:
    """
    Run the data generator.
    
    Args:
        api_url: Base URL of the API
        num_users: Number of concurrent users to simulate
        duration_seconds: How long to run the generator
        cheater_ratio: Ratio of cheater users (0-1)
        whale_ratio: Ratio of whale users (0-1)
    """
    logger.info(f"Starting generator: {num_users} users, {duration_seconds}s duration")
    logger.info(f"Cheater ratio: {cheater_ratio:.1%}, Whale ratio: {whale_ratio:.1%}")

    start_time = datetime.utcnow()
    total_events = 0
    successful_events = 0

    async with httpx.AsyncClient() as client:
        # Check API health
        try:
            health = await client.get(f"{api_url}/health", timeout=5.0)
            if health.status_code != 200:
                logger.error(f"API not healthy: {health.status_code}")
                return
            logger.info("API health check passed ✓")
        except Exception as e:
            logger.error(f"Cannot connect to API: {e}")
            return

        # Generate sessions continuously
        while (datetime.utcnow() - start_time).total_seconds() < duration_seconds:
            # Create batch of concurrent user sessions
            tasks = [
                generate_user_session(client, api_url, cheater_ratio, whale_ratio)
                for _ in range(min(num_users, 5))  # Batch of 5
            ]
            
            results = await asyncio.gather(*tasks)
            
            for total, success in results:
                total_events += total
                successful_events += success

            # Brief pause between batches
            await asyncio.sleep(0.5)

    duration = (datetime.utcnow() - start_time).total_seconds()
    logger.info(f"\n{'='*50}")
    logger.info(f"Generation complete!")
    logger.info(f"Total events: {total_events}")
    logger.info(f"Successful: {successful_events}")
    logger.info(f"Failed: {total_events - successful_events}")
    logger.info(f"Duration: {duration:.1f}s")
    logger.info(f"Rate: {total_events / duration:.1f} events/s")


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Game Telemetry Data Generator")
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="API base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--users",
        type=int,
        default=10,
        help="Number of concurrent users (default: 10)",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=60,
        help="Duration in seconds (default: 60)",
    )
    parser.add_argument(
        "--cheater-ratio",
        type=float,
        default=0.1,
        help="Ratio of cheaters (default: 0.1)",
    )
    parser.add_argument(
        "--whale-ratio",
        type=float,
        default=0.05,
        help="Ratio of whales (default: 0.05)",
    )

    args = parser.parse_args()

    asyncio.run(
        run_generator(
            api_url=args.api_url,
            num_users=args.users,
            duration_seconds=args.duration,
            cheater_ratio=args.cheater_ratio,
            whale_ratio=args.whale_ratio,
        )
    )


if __name__ == "__main__":
    main()
