# 🎮 Game Telemetry & Anomaly Detection Pipeline

A production-ready system bridging **Big Data Engineering**, **Backend Development**, and **Agentic AI** for real-time game telemetry processing and anomaly detection.

## 🏗️ Architecture

```
┌─────────────────┐     ┌──────────────┐     ┌─────────────────┐
│  Data Generator │────▶│  FastAPI     │────▶│  PostgreSQL 15  │
│  (Personas)     │     │  + Watchdog  │     │  (events_raw)   │
└─────────────────┘     └──────────────┘     └─────────────────┘
                                                      │
                        ┌──────────────┐              │
                        │  ETL Job     │◀─────────────┘
                        │  (Incremental)│
                        └──────────────┘
                                │
                                ▼
┌─────────────────┐     ┌──────────────┐
│  MCP Server     │     │  Dashboard   │
│  (AI Agent)     │     │  (Streamlit) │
└─────────────────┘     └──────────────┘
```

## 📋 Features

- **Real-time Event Ingestion**: Async FastAPI endpoint for high-throughput telemetry
- **Anomaly Detection**: Rule-based Watchdog engine (speedhacks, fraud detection)
- **Data Generator**: Persona-based synthetic data (Casual, Hardcore, Cheater, Whale)
- **ETL Pipeline**: Incremental loading with DAU, D1 retention, and revenue metrics
- **MCP Server**: AI agent interface for Claude Desktop integration
- **Dashboard**: Streamlit visualization with charts and alerts
- **Testing**: Comprehensive pytest suite with async support
- **CI/CD**: GitHub Actions for linting and testing

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Git

### 2. Clone & Setup

```bash
# Clone the repository
cd game_telemetry_pipeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
```

### 3. Start PostgreSQL

```bash
docker-compose up -d
```

The database will be automatically initialized with the schema from `core/init.sql`.

### 4. Run the API

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: http://localhost:8000/docs

### 5. Generate Test Data

```bash
# Generate 60 seconds of data with 10 concurrent users
python -m generator.main --users 10 --duration 60
```

### 6. Run ETL

```bash
# Run once
python -m etl.etl_job --once

# Or run continuously (every 5 minutes)
python -m etl.etl_job --interval 300
```

### 7. View Dashboard

```bash
streamlit run dashboard/app.py
```

Dashboard available at: http://localhost:8501

## 🤖 MCP Server (Claude Desktop Integration)

The MCP server allows Claude to interact with your telemetry database.

### Setup

1. **Start the MCP server** (optional - Claude will start it automatically):
   ```bash
   python -m mcp_server.server
   ```

2. **Configure Claude Desktop**

   Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

   ```json
   {
     "mcpServers": {
       "game-telemetry": {
         "command": "python",
         "args": ["-m", "mcp_server.server"],
         "cwd": "/path/to/game_telemetry_pipeline",
         "env": {
           "DATABASE_URL": "postgresql+asyncpg://telemetry:telemetry_secret@localhost:5432/game_telemetry"
         }
       }
     }
   }
   ```

3. **Restart Claude Desktop**

### Available Tools

| Tool | Description |
|------|-------------|
| `query_database` | Execute read-only SQL queries |
| `get_suspicious_users` | Get users flagged by Watchdog |
| `ban_user` | Ban a user with reason |
| `get_daily_stats` | Get aggregated daily metrics |

### Example Prompts

- "Show me the top 10 users with the most suspicious events"
- "What's our DAU trend for the last 7 days?"
- "Ban user cheater_123 for speedhacking"
- "Query the total revenue by day for this week"

## 📊 Database Schema

### events_raw
Main telemetry events table with JSONB payload.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| event_time | TIMESTAMPTZ | When event occurred |
| user_id | VARCHAR(255) | User identifier |
| session_id | VARCHAR(255) | Session identifier |
| event_name | VARCHAR(50) | Event type |
| payload | JSONB | Event-specific data |
| is_suspicious | BOOLEAN | Flagged by Watchdog |
| suspicion_reason | TEXT | Why flagged |
| ingested_at | TIMESTAMPTZ | When ingested |

### daily_stats
Aggregated analytics layer.

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Primary key |
| dau | INTEGER | Daily Active Users |
| d1_retention_rate | NUMERIC | Day 1 retention |
| total_revenue | NUMERIC | Revenue sum |
| suspicious_user_count | INTEGER | Flagged users |

## 🔍 Watchdog Rules

### Speedhack Detection
Flags `level_end` events where `duration_seconds < 5`.

### Whale/Fraud Detection
Flags `purchase` events where `amount > 1000`.

### Adding Custom Rules

```python
# watchdog/rules/custom_rule.py
from watchdog.engine import BaseRule

class MyCustomRule(BaseRule):
    @property
    def name(self) -> str:
        return "CUSTOM"

    async def evaluate(self, event) -> tuple[bool, str | None]:
        # Your logic here
        return False, None
```

Register in `watchdog/engine.py`:
```python
from watchdog.rules.custom_rule import MyCustomRule
self.register_rule(MyCustomRule())
```

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=. --cov-report=html

# Run specific test file
pytest tests/test_watchdog.py -v
```

## 📁 Project Structure

```
game_telemetry_pipeline/
├── api/
│   ├── main.py          # FastAPI entry point
│   ├── routes.py        # /event endpoint
│   ├── schemas.py       # Pydantic models
│   └── deps.py          # DB dependencies
├── core/
│   ├── config.py        # Environment config
│   ├── db.py            # Async database
│   └── init.sql         # Schema
├── watchdog/
│   ├── engine.py        # Rule engine
│   └── rules/           # Detection rules
├── etl/
│   ├── etl_job.py       # Incremental ETL
│   └── queries.sql      # Aggregations
├── mcp_server/
│   ├── server.py        # MCP server
│   └── tools.py         # AI tools
├── generator/
│   ├── main.py          # Data generator
│   └── personas.py      # User personas
├── dashboard/
│   └── app.py           # Streamlit app
├── tests/               # Unit tests
├── docker-compose.yml
└── requirements.txt
```

## 🔧 Configuration

All configuration via environment variables or `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| DATABASE_URL | postgresql+asyncpg://... | Async DB URL |
| API_HOST | 0.0.0.0 | API host |
| API_PORT | 8000 | API port |
| SPEEDHACK_THRESHOLD_SECONDS | 5.0 | Speedhack detection threshold |
| WHALE_AMOUNT_THRESHOLD | 1000.0 | Fraud detection threshold |

## 📄 License

MIT License - see LICENSE file for details.
# GameTelemetryPipeline
