"""Configuration management using Pydantic Settings."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = "postgresql+asyncpg://telemetry:telemetry_secret@localhost:5432/game_telemetry"
    
    # Sync database URL for Streamlit/MCP (non-async contexts)
    database_url_sync: str = "postgresql://telemetry:telemetry_secret@localhost:5432/game_telemetry"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = False

    # Watchdog
    speedhack_threshold_seconds: float = 5.0
    whale_amount_threshold: float = 1000.0

    # Discord Webhook (simulated)
    discord_webhook_url: str | None = None

    # ETL
    etl_batch_size: int = 10000


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
