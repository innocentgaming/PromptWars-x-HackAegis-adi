"""Comprehensive test suite for AegisMed AI backend."""

from __future__ import annotations

import pytest
from app.main import app
from app.store import store
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _reset_store() -> None:
    store.reset_demo()


def _auth_header(client: TestClient, role: str, name: str = "TestUser") -> dict[str, str]:
    resp = client.post("/api/auth/session", json={"role": role, "actor_name": name})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_security_headers() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


def test_auth_and_rbac_enforcement() -> None:
    client = TestClient(app)
    # Unauthenticated access rejected
    assert client.get("/api/network/overview").status_code == 401
    # Tampered token rejected
    assert (
        client.get(
            "/api/network/overview",
            headers={"Authorization": "Bearer invalid.signature"},
        ).status_code
        == 401
    )

    # Patient cannot reset simulation or approve transfers
    patient_headers = _auth_header(client, "patient", "Alice")
    assert client.post("/api/simulation/reset", headers=patient_headers).status_code == 403
    assert (
        client.post(
            "/api/transfers/TRF-NONE/decide",
            json={"decision": "approve"},
            headers=patient_headers,
        ).status_code
        == 403
    )


def test_surge_aware_emergency_routing_checks_stock_and_beds() -> None:
    client = TestClient(app)
    patient_headers = _auth_header(client, "patient", "SOS Caller")
    resp = client.post(
        "/api/emergencies",
        headers=patient_headers,
        json={
            "patient_alias": "Trauma-Unit-Test",
            "condition": "Severe Hemorrhage",
            "severity": "critical",
            "required_item_id": "BLOOD-ON",
            "required_units": 4,
            "origin_x": 74.0,
            "origin_y": 36.0,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["assigned_facility_id"] != "FAC-EAST"  # Eastvale has low stock & low beds
    assert data["eta_minutes"] >= 4
    assert "verified" in data["match_reason"]


def test_ml_forecasts_and_milp_optimizer_respect_safety_stock() -> None:
    client = TestClient(app)
    admin_headers = _auth_header(client, "admin", "ChiefAdmin")
    overview = client.get("/api/network/overview", headers=admin_headers).json()

    forecasts = overview["forecasts"]
    assert len(forecasts) >= 8
    for fc in forecasts:
        assert fc["ci_90_low"] <= fc["days_remaining"] <= fc["ci_90_high"]
        assert fc["holdout_mae"] >= 0.0

    transfers = overview["transfers"]
    assert len(transfers) >= 1
    first_trf = transfers[0]
    assert first_trf["cold_chain_verified"] is True
    assert first_trf["fefo_expiry_days"] > 7

    # Approve transfer and verify donor stock remains >= safety stock
    dec_resp = client.post(
        f"/api/transfers/{first_trf['id']}/decide",
        headers=admin_headers,
        json={"decision": "approve", "note": "Verified in pytest"},
    )
    assert dec_resp.status_code == 200
    assert dec_resp.json()["status"] == "approved"

    donor_batches = [
        b
        for b in store.batches
        if b.facility_id == first_trf["from_facility_id"]
        and b.item_id == first_trf["item_id"]
    ]
    assert sum(b.quantity for b in donor_batches) >= donor_batches[0].safety_stock


def test_five_agent_orchestrator_and_nine_step_simulation() -> None:
    client = TestClient(app)
    admin_headers = _auth_header(client, "admin", "SimAdmin")

    brief_resp = client.post(
        "/api/orchestrator/brief",
        headers=admin_headers,
        json={"question": "What is the top cold-chain priority?"},
    )
    assert brief_resp.status_code == 200
    brief = brief_resp.json()
    assert brief["synthesis_mode"] in {"deterministic-rag", "gemini-flash"}
    assert len(brief["agent_reports"]) == 5
    assert len(brief["rag_protocols"]) >= 3

    for expected_step in range(1, 10):
        step_resp = client.post("/api/simulation/step", headers=admin_headers)
        assert step_resp.status_code == 200
        assert step_resp.json()["step"] == expected_step

    reset_resp = client.post("/api/simulation/reset", headers=admin_headers)
    assert reset_resp.status_code == 200
    assert reset_resp.json()["simulation_step"] == "0"
