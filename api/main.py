"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from core.config import get_settings
from core.db import close_db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    logger.info("Starting Game Telemetry API...")
    logger.info(f"Database: {settings.database_url.split('@')[-1]}")  # Log without credentials
    yield
    logger.info("Shutting down Game Telemetry API...")
    await close_db()


app = FastAPI(
    title="Game Telemetry API",
    description="Real-time game telemetry ingestion and anomaly detection",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, tags=["telemetry"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Game Telemetry API",
        "version": "1.0.0",
        "docs": "/docs",
    }
