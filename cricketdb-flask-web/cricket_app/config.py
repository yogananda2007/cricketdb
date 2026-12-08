"""Configuration settings for the CricketDB Flask web application."""

from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    APP_NAME: str = "CricketDB"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "cricketdb-dev-secret-key")
    DEBUG: bool = os.getenv("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"}
    PORT: int = int(os.getenv("PORT", "5050"))

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///cricketdb.db")
    AUTO_SEED_DB: bool = os.getenv("AUTO_SEED_DB", "true").lower() in {"1", "true", "yes"}

    CRICKET_API_BASE_URL: str = os.getenv(
        "CRICKET_API_BASE_URL", "https://api.cricapi.com/v1"
    )
    CRICKET_API_KEY: str = os.getenv("CRICKET_API_KEY", "")
    CRICKET_API_TIMEOUT_SECONDS: float = float(
        os.getenv("CRICKET_API_TIMEOUT_SECONDS", "10.0")
    )
