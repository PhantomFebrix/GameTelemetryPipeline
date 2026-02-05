-- Game Telemetry Pipeline Database Schema
-- PostgreSQL 15

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Table 1: events_raw - Main telemetry events table
CREATE TABLE IF NOT EXISTS events_raw (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_time TIMESTAMPTZ NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    event_name VARCHAR(50) NOT NULL CHECK (
        event_name IN ('session_start', 'level_end', 'purchase', 'admin_ban')
    ),
    payload JSONB NOT NULL DEFAULT '{}',
    is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
    suspicion_reason TEXT,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for events_raw
CREATE INDEX IF NOT EXISTS idx_events_raw_event_time ON events_raw(event_time);
CREATE INDEX IF NOT EXISTS idx_events_raw_user_id ON events_raw(user_id);
CREATE INDEX IF NOT EXISTS idx_events_raw_session_id ON events_raw(session_id);
CREATE INDEX IF NOT EXISTS idx_events_raw_event_name ON events_raw(event_name);
CREATE INDEX IF NOT EXISTS idx_events_raw_is_suspicious ON events_raw(is_suspicious) WHERE is_suspicious = TRUE;
CREATE INDEX IF NOT EXISTS idx_events_raw_ingested_at ON events_raw(ingested_at);

-- GIN Index for high-performance JSON querying on payload
CREATE INDEX IF NOT EXISTS idx_events_raw_payload_gin ON events_raw USING GIN (payload);

-- Table 2: daily_stats - Analytics aggregation layer
CREATE TABLE IF NOT EXISTS daily_stats (
    date DATE PRIMARY KEY,
    dau INTEGER NOT NULL DEFAULT 0,
    d1_retention_rate NUMERIC(5, 4) DEFAULT 0.0,
    total_revenue NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    suspicious_user_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index for daily_stats date queries
CREATE INDEX IF NOT EXISTS idx_daily_stats_date ON daily_stats(date DESC);

-- Table 3: etl_state - For incremental loading state management
CREATE TABLE IF NOT EXISTS etl_state (
    job_name VARCHAR(100) PRIMARY KEY,
    last_processed_time TIMESTAMPTZ NOT NULL DEFAULT '1970-01-01 00:00:00+00',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Initialize ETL state for daily stats job
INSERT INTO etl_state (job_name, last_processed_time) 
VALUES ('daily_stats_etl', '1970-01-01 00:00:00+00')
ON CONFLICT (job_name) DO NOTHING;

-- Comment on tables
COMMENT ON TABLE events_raw IS 'Raw game telemetry events with anomaly detection flags';
COMMENT ON TABLE daily_stats IS 'Daily aggregated statistics for analytics dashboards';
COMMENT ON TABLE etl_state IS 'State management for incremental ETL jobs';

-- Comment on key columns
COMMENT ON COLUMN events_raw.payload IS 'JSONB column for flexible event-specific data (level info, purchase details, etc.)';
COMMENT ON COLUMN events_raw.is_suspicious IS 'Flag set by Watchdog service when anomalies are detected';
COMMENT ON COLUMN events_raw.suspicion_reason IS 'Detailed reason for suspicion (e.g., speedhack, whale fraud)';
COMMENT ON COLUMN daily_stats.d1_retention_rate IS 'Day 1 retention rate (users who returned next day / total users)';
