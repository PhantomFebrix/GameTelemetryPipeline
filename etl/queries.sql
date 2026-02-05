-- ETL Queries for Game Telemetry Pipeline
-- These queries are used by the ETL job to calculate daily statistics

-- Query 1: Daily Active Users (DAU)
-- Count unique users who had any activity on a given date
-- [DAU_QUERY]
SELECT 
    DATE(event_time) AS date,
    COUNT(DISTINCT user_id) AS dau
FROM events_raw
WHERE ingested_at > :last_processed_time
  AND ingested_at <= :current_time
GROUP BY DATE(event_time)
ORDER BY date;


-- Query 2: D1 Retention Rate
-- Calculate the ratio of users who returned the next day
-- Uses a self-join to find users active on consecutive days
-- [D1_RETENTION_QUERY]
WITH daily_users AS (
    SELECT DISTINCT 
        DATE(event_time) AS activity_date,
        user_id
    FROM events_raw
    WHERE event_time >= :start_date
      AND event_time < :end_date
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
    users_day1,
    users_returned,
    CASE 
        WHEN users_day1 > 0 THEN ROUND(users_returned::NUMERIC / users_day1, 4)
        ELSE 0 
    END AS d1_retention_rate
FROM retention
ORDER BY date;


-- Query 3: Total Revenue by Day
-- Sum all purchase amounts grouped by day
-- [REVENUE_QUERY]
SELECT 
    DATE(event_time) AS date,
    COALESCE(SUM((payload->>'amount')::NUMERIC), 0) AS total_revenue
FROM events_raw
WHERE event_name = 'purchase'
  AND ingested_at > :last_processed_time
  AND ingested_at <= :current_time
GROUP BY DATE(event_time)
ORDER BY date;


-- Query 4: Suspicious User Count by Day
-- Count unique users flagged as suspicious
-- [SUSPICIOUS_USERS_QUERY]
SELECT 
    DATE(event_time) AS date,
    COUNT(DISTINCT user_id) AS suspicious_user_count
FROM events_raw
WHERE is_suspicious = TRUE
  AND ingested_at > :last_processed_time
  AND ingested_at <= :current_time
GROUP BY DATE(event_time)
ORDER BY date;


-- Query 5: Upsert Daily Stats
-- Insert or update daily statistics
-- [UPSERT_DAILY_STATS]
INSERT INTO daily_stats (date, dau, d1_retention_rate, total_revenue, suspicious_user_count, updated_at)
VALUES (:date, :dau, :d1_retention_rate, :total_revenue, :suspicious_user_count, NOW())
ON CONFLICT (date) DO UPDATE SET
    dau = EXCLUDED.dau,
    d1_retention_rate = EXCLUDED.d1_retention_rate,
    total_revenue = EXCLUDED.total_revenue,
    suspicious_user_count = EXCLUDED.suspicious_user_count,
    updated_at = NOW();


-- Query 6: Get ETL State
-- [GET_ETL_STATE]
SELECT last_processed_time
FROM etl_state
WHERE job_name = :job_name;


-- Query 7: Update ETL State
-- [UPDATE_ETL_STATE]
UPDATE etl_state
SET last_processed_time = :last_processed_time, updated_at = NOW()
WHERE job_name = :job_name;


-- Query 8: Combined Daily Stats Query
-- Get all metrics for a date range in one query
-- [COMBINED_STATS_QUERY]
WITH daily_metrics AS (
    SELECT 
        DATE(event_time) AS date,
        COUNT(DISTINCT user_id) AS dau,
        COUNT(DISTINCT CASE WHEN is_suspicious THEN user_id END) AS suspicious_user_count
    FROM events_raw
    WHERE ingested_at > :last_processed_time
      AND ingested_at <= :current_time
    GROUP BY DATE(event_time)
),
daily_revenue AS (
    SELECT 
        DATE(event_time) AS date,
        COALESCE(SUM((payload->>'amount')::NUMERIC), 0) AS total_revenue
    FROM events_raw
    WHERE event_name = 'purchase'
      AND ingested_at > :last_processed_time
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
ORDER BY m.date;
