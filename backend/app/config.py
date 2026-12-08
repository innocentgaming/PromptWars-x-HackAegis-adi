"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for AegisMed AI."""

    app_env: str
    auth_secret: str
    cors_origins: tuple[str, ...]
    rate_limit_per_minute: int
    gemini_api_key: str
    gemini_model: str


def load_settings() -> Settings:
    """Load settings with safe ephemeral defaults for local/synthetic mode."""
    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    auth_secret = os.getenv("AUTH_SECRET") or secrets.token_urlsafe(32)
    try:
        rate_limit = max(10, int(os.getenv("RATE_LIMIT_PER_MINUTE", "120")))
    except ValueError:
        rate_limit = 120

    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        auth_secret=auth_secret,
        cors_origins=origins,
        rate_limit_per_minute=rate_limit,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
    )


settings = load_settings()
