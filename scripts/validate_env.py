"""Environment configuration validator for development and production."""

from __future__ import annotations

import os
import sys


def validate_environment() -> int:
    env = os.getenv("APP_ENV", "development").lower()
    db_url = os.getenv("DATABASE_URL", "sqlite:///./medigrid_dev.db")
    auth_secret = os.getenv("AUTH_SECRET", "").strip()
    cors = os.getenv("CORS_ORIGINS", "http://localhost:5173").strip()

    if env == "production":
        errors: list[str] = []
        if len(auth_secret) < 32:
            errors.append("AUTH_SECRET must be at least 32 characters in production.")
        if db_url.startswith("sqlite"):
            errors.append("Production DATABASE_URL should target PostgreSQL, not SQLite.")
        if "*" in cors:
            errors.append("Wildcard '*' is forbidden in CORS_ORIGINS.")
        if errors:
            for e in errors:
                print(f"ENV ERROR: {e}", file=sys.stderr)
            return 1

    print(f"Environment validated cleanly (APP_ENV={env}, DB={db_url.split('://')[0]}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_environment())
