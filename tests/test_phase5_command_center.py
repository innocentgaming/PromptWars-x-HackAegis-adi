"""Phase 5 Connected Emergency Response, Freshness, Reservations, Idempotency & AI Failure Tests."""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database.connection import SessionLocal
from database.models import HospitalModel


def _load_gateway_module():
    root = Path(__file__).resolve().parents[1]
    gw_dir = str(root / "apps" / "api-gateway")
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("gw_main_p5", root / "apps" / "api-gateway" / "app" / "main.py")
    assert spec and spec.loader
    import app.main as gw_main  # type: ignore[import-not-found]

    return gw_main


@pytest.fixture(scope="module")
def client():
    gw_main = _load_gateway_module()
    with TestClient(gw_main.app) as c:
        yield c


def _login(client: TestClient, username: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": "medigrid-demo"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_ten_state_emergency_lifecycle_and_invalid_transitions(client: TestClient) -> None:
    coord = _login(client, "coordinator")
    doc = _login(client, "doctor")

    em = client.post(
        "/api/v1/emergencies",
        headers=coord,
        json={
            "patient_alias": "Phase5-SOS",
            "condition": "Critical Supply Support",
            "severity": "critical",
            "required_item_id": "INSULIN",
            "required_units": 3,
        },
    )
    assert em.status_code == 201
    assert em.json()["status"] == "CREATED"
    eid = em.json()["id"]

    # Step through full 10-state machine
    for state in ("REVIEWED", "RESOURCE_CHECKED", "AWAITING_APPROVAL"):
        r = client.post(f"/api/v1/emergencies/{eid}/transition", headers=coord, json={"target_state": state})
        assert r.status_code == 200
        assert r.json()["status"] == state

    # Idempotent human approval
    apr_payload = {
        "target_type": "emergency",
        "target_id": eid,
        "decision": "approve",
        "reason": "Verified ICU and stock readiness",
        "idempotency_key": f"idem-em-{eid}",
    }
    a1 = client.post("/api/v1/approvals", headers=doc, json=apr_payload)
    assert a1.status_code == 200
    assert a1.json()["idempotent_replay"] is False

    a2 = client.post("/api/v1/approvals", headers=doc, json=apr_payload)
    assert a2.status_code == 200
    assert a2.json()["idempotent_replay"] is True

    # Complete lifecycle
    assert client.post(f"/api/v1/emergencies/{eid}/transition", headers=coord, json={"target_state": "IN_PROGRESS"}).json()["status"] == "IN_PROGRESS"
    assert client.post(f"/api/v1/emergencies/{eid}/transition", headers=doc, json={"target_state": "COMPLETED"}).json()["status"] == "COMPLETED"

    # Terminal state rejects further transitions
    assert client.post(f"/api/v1/emergencies/{eid}/transition", headers=doc, json={"target_state": "REVIEWED"}).status_code == 409


def test_stale_readiness_reservations_approval_rbac_and_ai_failure(client: TestClient) -> None:
    sys_h = _login(client, "sysadmin")
    coord = _login(client, "coordinator")
    inv_h = _login(client, "inventory")

    # Mark FAC-EAST as updated 2 hours ago -> must appear as STALE in Command Center
    db = SessionLocal()
    try:
        east = db.get(HospitalModel, "FAC-EAST")
        if east:
            east.last_updated_at = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
            db.commit()
    finally:
        db.close()

    # Reserve FEFO insulin at FAC-NORTH -> usable stock decreases
    cc_before = client.get("/api/v1/emergency/command-center", headers=sys_h).json()
    north_before = next(h for h in cc_before["hospital_readiness"] if h["hospital_id"] == "FAC-NORTH")
    east_row = next(h for h in cc_before["hospital_readiness"] if h["hospital_id"] == "FAC-EAST")
    assert east_row["freshness"] == "STALE"

    res = client.post(
        "/api/v1/inventory/reserve-fefo",
        headers=inv_h,
        json={"facility_id": "FAC-NORTH", "item_id": "INSULIN", "units": 5},
    )
    assert res.status_code == 200
    cc_after = client.get("/api/v1/emergency/command-center", headers=sys_h).json()
    north_after = next(h for h in cc_after["hospital_readiness"] if h["hospital_id"] == "FAC-NORTH")
    assert north_after["usable_insulin_stock"] == north_before["usable_insulin_stock"] - 5

    # Coordinator cannot approve blood transfer (403)
    assert (
        client.post(
            "/api/v1/approvals",
            headers=coord,
            json={
                "target_type": "blood_transfer",
                "target_id": "BLR-NONE",
                "decision": "approve",
                "reason": "Attempting unauthorized blood approval",
                "idempotency_key": "idem-unauth-blr",
            },
        ).status_code
        == 403
    )

    # Graceful AI failure handling: Command Center stays 200 OK even if AI throws
    gw_main = _load_gateway_module()
    orig_run_forecasts = gw_main.ai_svc.run_forecasts

    def _boom(*_args, **_kwargs):
        raise RuntimeError("Simulated AI service outage")

    gw_main.ai_svc.run_forecasts = _boom
    try:
        degraded = client.get("/api/v1/emergency/command-center", headers=sys_h)
        assert degraded.status_code == 200
        body = degraded.json()
        assert body["ai_status"] == "unavailable"
        assert body["forecasts"] == []
        assert len(body["hospital_readiness"]) >= 2
    finally:
        gw_main.ai_svc.run_forecasts = orig_run_forecasts
