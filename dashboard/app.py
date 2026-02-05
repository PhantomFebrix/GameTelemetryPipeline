"""Streamlit Dashboard for Game Telemetry."""

import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor

# Page configuration
st.set_page_config(
    page_title="Game Telemetry Dashboard",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Database connection
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://telemetry:telemetry_secret@localhost:5432/game_telemetry"
)


@st.cache_resource
def get_connection():
    """Get database connection."""
    return psycopg2.connect(DATABASE_URL)


def execute_query(query: str, params: dict = None) -> pd.DataFrame:
    """Execute a query and return results as DataFrame."""
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params or {})
            rows = cur.fetchall()
            return pd.DataFrame(rows)
    except Exception as e:
        st.error(f"Database error: {e}")
        return pd.DataFrame()


def get_latest_stats() -> dict:
    """Get the latest daily stats."""
    query = """
        SELECT dau, total_revenue, suspicious_user_count, d1_retention_rate, date
        FROM daily_stats
        ORDER BY date DESC
        LIMIT 1
    """
    df = execute_query(query)
    if df.empty:
        return {"dau": 0, "revenue": 0, "suspicious": 0, "retention": 0, "date": "N/A"}
    row = df.iloc[0]
    return {
        "dau": int(row.get("dau", 0)),
        "revenue": float(row.get("total_revenue", 0)),
        "suspicious": int(row.get("suspicious_user_count", 0)),
        "retention": float(row.get("d1_retention_rate", 0)),
        "date": str(row.get("date", "N/A")),
    }


def get_dau_trend(days: int = 7) -> pd.DataFrame:
    """Get DAU trend for the specified number of days."""
    query = """
        SELECT date, dau, total_revenue, suspicious_user_count
        FROM daily_stats
        ORDER BY date DESC
        LIMIT %(days)s
    """
    df = execute_query(query, {"days": days})
    if not df.empty:
        df = df.sort_values("date")
    return df


def get_suspicious_events(limit: int = 50) -> pd.DataFrame:
    """Get the latest suspicious events."""
    query = """
        SELECT 
            user_id, 
            session_id, 
            event_name, 
            suspicion_reason,
            payload,
            event_time,
            ingested_at
        FROM events_raw
        WHERE is_suspicious = TRUE
        ORDER BY ingested_at DESC
        LIMIT %(limit)s
    """
    return execute_query(query, {"limit": limit})


def get_event_counts() -> pd.DataFrame:
    """Get event counts by type for the last 24 hours."""
    query = """
        SELECT event_name, COUNT(*) as count
        FROM events_raw
        WHERE event_time > NOW() - INTERVAL '24 hours'
        GROUP BY event_name
        ORDER BY count DESC
    """
    return execute_query(query)


def get_hourly_activity() -> pd.DataFrame:
    """Get hourly event activity for the last 24 hours."""
    query = """
        SELECT 
            DATE_TRUNC('hour', event_time) as hour,
            COUNT(*) as events,
            COUNT(DISTINCT user_id) as users
        FROM events_raw
        WHERE event_time > NOW() - INTERVAL '24 hours'
        GROUP BY DATE_TRUNC('hour', event_time)
        ORDER BY hour
    """
    return execute_query(query)


# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 20px;
        border-radius: 10px;
        color: white;
    }
    .stMetric {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.title("🎮 Game Telemetry Dashboard")
st.markdown("Real-time monitoring of game events and anomaly detection")

# Sidebar
st.sidebar.header("Settings")
auto_refresh = st.sidebar.checkbox("Auto-refresh (30s)", value=False)
days_to_show = st.sidebar.slider("Trend days", 3, 30, 7)

if auto_refresh:
    st.sidebar.info("Dashboard will refresh every 30 seconds")
    import time
    time.sleep(0.1)  # Small delay
    st.rerun()

# Latest Stats
st.header("📊 Today's Metrics")
stats = get_latest_stats()

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Daily Active Users",
        value=f"{stats['dau']:,}",
        delta=None,
        help="Unique users active today"
    )

with col2:
    st.metric(
        label="Revenue",
        value=f"${stats['revenue']:,.2f}",
        delta=None,
        help="Total revenue today"
    )

with col3:
    st.metric(
        label="Suspicious Users",
        value=f"{stats['suspicious']:,}",
        delta=None,
        help="Users flagged by Watchdog"
    )

with col4:
    st.metric(
        label="D1 Retention",
        value=f"{stats['retention']:.1%}",
        delta=None,
        help="Day 1 retention rate"
    )

st.caption(f"Last updated: {stats['date']}")

# Charts
st.header("📈 Trends")

col_chart1, col_chart2 = st.columns(2)

with col_chart1:
    st.subheader("DAU Over Time")
    dau_df = get_dau_trend(days_to_show)
    
    if not dau_df.empty:
        fig = px.line(
            dau_df,
            x="date",
            y="dau",
            title="",
            markers=True,
        )
        fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Users",
            hovermode="x unified",
        )
        fig.update_traces(
            line=dict(color="#667eea", width=3),
            marker=dict(size=8),
        )
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No DAU data available. Run the ETL job to generate statistics.")

with col_chart2:
    st.subheader("Revenue Over Time")
    
    if not dau_df.empty:
        fig = px.bar(
            dau_df,
            x="date",
            y="total_revenue",
            title="",
        )
        fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Revenue ($)",
        )
        fig.update_traces(marker_color="#764ba2")
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No revenue data available.")

# Event Distribution
col_events1, col_events2 = st.columns(2)

with col_events1:
    st.subheader("Event Distribution (24h)")
    events_df = get_event_counts()
    
    if not events_df.empty:
        fig = px.pie(
            events_df,
            values="count",
            names="event_name",
            title="",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No events in the last 24 hours.")

with col_events2:
    st.subheader("Hourly Activity (24h)")
    hourly_df = get_hourly_activity()
    
    if not hourly_df.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=hourly_df["hour"],
            y=hourly_df["events"],
            name="Events",
            line=dict(color="#667eea"),
        ))
        fig.add_trace(go.Scatter(
            x=hourly_df["hour"],
            y=hourly_df["users"],
            name="Users",
            line=dict(color="#764ba2"),
        ))
        fig.update_layout(
            xaxis_title="Hour",
            yaxis_title="Count",
            hovermode="x unified",
        )
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No hourly activity data.")

# Suspicious Events
st.header("🚨 Suspicious Events")

suspicious_df = get_suspicious_events(50)

if not suspicious_df.empty:
    # Format the dataframe
    display_df = suspicious_df[["user_id", "event_name", "suspicion_reason", "event_time"]].copy()
    display_df["event_time"] = pd.to_datetime(display_df["event_time"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    display_df.columns = ["User ID", "Event", "Reason", "Time"]
    
    st.dataframe(
        display_df,
        width="stretch",
        hide_index=True,
    )
    
    # Show stats
    col1, col2 = st.columns(2)
    with col1:
        st.info(f"Total suspicious events: {len(suspicious_df)}")
    with col2:
        unique_users = suspicious_df["user_id"].nunique()
        st.warning(f"Unique suspicious users: {unique_users}")
else:
    st.success("No suspicious events detected! 🎉")

# Footer
st.divider()
st.caption("Game Telemetry Pipeline v1.0.0 | Powered by FastAPI, PostgreSQL, and Streamlit")

# Auto-refresh logic
if auto_refresh:
    import time
    time.sleep(30)
    st.rerun()
