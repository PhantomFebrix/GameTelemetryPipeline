"""ETL job for incremental loading and aggregation."""

import argparse
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.db import async_session_maker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

JOB_NAME = "daily_stats_etl"


async def get_etl_state(session: AsyncSession) -> datetime:
    """Get the last processed time from ETL state."""
    query = text("""
        SELECT last_processed_time
        FROM etl_state
        WHERE job_name = :job_name
    """)
    result = await session.execute(query, {"job_name": JOB_NAME})
    row = result.fetchone()
    
    if row:
        return row.last_processed_time
    return datetime(1970, 1, 1)


async def update_etl_state(session: AsyncSession, processed_time: datetime) -> None:
    """Update the ETL state with the new processed time."""
    query = text("""
        INSERT INTO etl_state (job_name, last_processed_time, updated_at)
        VALUES (:job_name, :last_processed_time, NOW())
        ON CONFLICT (job_name) DO UPDATE SET
            last_processed_time = :last_processed_time,
            updated_at = NOW()
    """)
    await session.execute(
        query,
        {"job_name": JOB_NAME, "last_processed_time": processed_time},
    )


async def calculate_daily_stats(
    session: AsyncSession,
    last_processed: datetime,
    current_time: datetime,
) -> list[dict[str, Any]]:
    """
    Calculate daily statistics for new events.
    
    Returns a list of daily stats dictionaries.
    """
    # Combined query to get all metrics
    query = text("""
        WITH daily_metrics AS (
            SELECT 
                DATE(event_time) AS date,
                COUNT(DISTINCT user_id) AS dau,
                COUNT(DISTINCT CASE WHEN is_suspicious THEN user_id END) AS suspicious_user_count
            FROM events_raw
            WHERE ingested_at > :last_processed
              AND ingested_at <= :current_time
            GROUP BY DATE(event_time)
        ),
        daily_revenue AS (
            SELECT 
                DATE(event_time) AS date,
                COALESCE(SUM((payload->>'amount')::NUMERIC), 0) AS total_revenue
            FROM events_raw
            WHERE event_name = 'purchase'
              AND ingested_at > :last_processed
              AND ingested_at <= :current_time
            GROUP BY DATE(event_time)
        )
        SELECT 
            m.date,
            m.dau,
            m.suspicious_user_count,
            COALESCE(r.total_revenue, 0) AS total_revenue
        FROM daily_metrics m
        LEFT JOIN daily_revenue r ON m.date = r.date
        ORDER BY m.date
    """)

    result = await session.execute(
        query,
        {"last_processed": last_processed, "current_time": current_time},
    )
    rows = result.fetchall()

    return [
        {
            "date": row.date,
            "dau": row.dau,
            "suspicious_user_count": row.suspicious_user_count,
            "total_revenue": float(row.total_revenue),
        }
        for row in rows
    ]


async def calculate_d1_retention(
    session: AsyncSession,
    start_date: datetime,
    end_date: datetime,
) -> dict[datetime, float]:
    """
    Calculate D1 retention rates using self-join.
    
    Returns a dictionary mapping date to retention rate.
    """
    query = text("""
        WITH daily_users AS (
            SELECT DISTINCT 
                DATE(event_time) AS activity_date,
                user_id
            FROM events_raw
            WHERE DATE(event_time) >= :start_date
              AND DATE(event_time) <= :end_date
        ),
        retention AS (
            SELECT 
                d1.activity_date AS date,
                COUNT(DISTINCT d1.user_id) AS users_day1,
                COUNT(DISTINCT d2.user_id) AS users_returned
            FROM daily_users d1
            LEFT JOIN daily_users d2 
                ON d1.user_id = d2.user_id 
                AND d2.activity_date = d1.activity_date + INTERVAL '1 day'
            GROUP BY d1.activity_date
        )
        SELECT 
            date,
            CASE 
                WHEN users_day1 > 0 THEN ROUND(users_returned::NUMERIC / users_day1, 4)
                ELSE 0 
            END AS d1_retention_rate
        FROM retention
        ORDER BY date
    """)

    result = await session.execute(
        query,
        {"start_date": start_date.date(), "end_date": end_date.date()},
    )
    rows = result.fetchall()

    return {row.date: float(row.d1_retention_rate) for row in rows}


async def upsert_daily_stats(
    session: AsyncSession,
    stats: dict[str, Any],
) -> None:
    """Upsert a single day's statistics."""
    query = text("""
        INSERT INTO daily_stats (date, dau, d1_retention_rate, total_revenue, suspicious_user_count, updated_at)
        VALUES (:date, :dau, :d1_retention_rate, :total_revenue, :suspicious_user_count, NOW())
        ON CONFLICT (date) DO UPDATE SET
            dau = EXCLUDED.dau,
            d1_retention_rate = EXCLUDED.d1_retention_rate,
            total_revenue = EXCLUDED.total_revenue,
            suspicious_user_count = EXCLUDED.suspicious_user_count,
            updated_at = NOW()
    """)
    await session.execute(query, stats)


async def run_etl_job() -> None:
    """Run the complete ETL job."""
    logger.info("Starting ETL job...")
    
    async with async_session_maker() as session:
        try:
            # Get last processed time
            last_processed = await get_etl_state(session)
            current_time = datetime.utcnow()
            
            logger.info(f"Processing events from {last_processed} to {current_time}")

            # Calculate daily stats
            daily_stats = await calculate_daily_stats(
                session, last_processed, current_time
            )

            if not daily_stats:
                logger.info("No new events to process")
                return

            logger.info(f"Found data for {len(daily_stats)} days")

            # Get date range for retention calculation
            start_date = min(s["date"] for s in daily_stats)
            end_date = max(s["date"] for s in daily_stats)
            
            # Calculate D1 retention (needs +1 day for next-day returns)
            retention_rates = await calculate_d1_retention(
                session,
                datetime.combine(start_date, datetime.min.time()) - timedelta(days=1),
                datetime.combine(end_date, datetime.max.time()) + timedelta(days=1),
            )

            # Upsert stats with retention
            for stats in daily_stats:
                stats["d1_retention_rate"] = retention_rates.get(stats["date"], 0.0)
                await upsert_daily_stats(session, stats)
                logger.info(
                    f"  {stats['date']}: DAU={stats['dau']}, "
                    f"Revenue=${stats['total_revenue']:.2f}, "
                    f"Suspicious={stats['suspicious_user_count']}, "
                    f"D1 Retention={stats['d1_retention_rate']:.2%}"
                )

            # Update ETL state
            await update_etl_state(session, current_time)
            await session.commit()

            logger.info("ETL job completed successfully ✓")

        except Exception as e:
            logger.error(f"ETL job failed: {e}")
            await session.rollback()
            raise


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Game Telemetry ETL Job")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit (default: continuous)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Interval between runs in seconds (default: 300)",
    )

    args = parser.parse_args()

    if args.once:
        asyncio.run(run_etl_job())
    else:
        async def continuous_run():
            while True:
                try:
                    await run_etl_job()
                except Exception as e:
                    logger.error(f"ETL run failed: {e}")
                logger.info(f"Sleeping for {args.interval} seconds...")
                await asyncio.sleep(args.interval)

        asyncio.run(continuous_run())


if __name__ == "__main__":
    main()
