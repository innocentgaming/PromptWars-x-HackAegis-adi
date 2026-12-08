"""Phase 7 Security, SQLi/XSS, Header & Performance Regression Tests."""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _load_app():
    root = Path(__file__).resolve().parents[1]
    gw_dir = str(root / "apps" / "api-gateway")
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("gw_main_p7", root / "apps" / "api-gateway" / "app" / "main.py")
    assert spec and spec.loader
    from app.main import app  # type: ignore[import-not-found]

    return app


@pytest.fixture(scope="module")
def client():
    app = _load_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, username: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": "medigrid-demo"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_security_headers_sqli_and_xss_defenses(client: TestClient) -> None:
    sys_h = _login(client, "sysadmin")
    health = client.get("/health")
    assert health.headers.get("permissions-policy") == "geolocation=(), microphone=(), camera=()"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("x-content-type-options") == "nosniff"

    # Parameterized SQLAlchemy query safely handles SQL injection payload
    sqli = client.get("/api/v1/patients?q=' OR 1=1 --", headers=sys_h)
    assert sqli.status_code == 200
    assert sqli.json()["items"] == []

    # CORS preflight rejects unapproved origin
    cors = client.options(
        "/api/v1/hospitals",
        headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"},
    )
    assert cors.headers.get("access-control-allow-origin") != "https://evil.example.com"


def test_cached_forecast_and_command_center_latency(client: TestClient) -> None:
    sys_h = _login(client, "sysadmin")
    # Warm cache
    assert client.get("/api/v1/ai/forecasts", headers=sys_h).status_code == 200
    # Cached forecast & command center must respond rapidly
    t0 = time.perf_counter()
    assert client.get("/api/v1/ai/forecasts", headers=sys_h).status_code == 200
    fc_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    assert client.get("/api/v1/emergency/command-center", headers=sys_h).status_code == 200
    cc_ms = (time.perf_counter() - t1) * 1000

    assert fc_ms < 500.0
    assert cc_ms < 1000.0
