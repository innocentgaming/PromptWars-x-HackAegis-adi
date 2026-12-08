"""Ensure a clean, idempotent SQLite test database for every pytest session."""

from __future__ import annotations

import os
from pathlib import Path

_TEST_DB = Path(__file__).resolve().parents[1] / "medigrid_test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
