"""Centralized configuration for MediGrid AI API Gateway."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings with safe ephemeral dev defaults."""

    APP_NAME: str = "MediGrid AI"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    DATABASE_URL: str = "sqlite:///./medigrid_dev.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    AUTH_SECRET: str = ""
    RATE_LIMIT_PER_MINUTE: int = 120
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-flash-latest"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def effective_auth_secret(self) -> str:
        if self.AUTH_SECRET.strip():
            return self.AUTH_SECRET.strip()
        if self.APP_ENV.lower() == "production":
            raise RuntimeError("AUTH_SECRET must be set in production.")
        return os.environ.setdefault("_MEDIGRID_DEV_SECRET", secrets.token_urlsafe(32))


@lru_cache
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
