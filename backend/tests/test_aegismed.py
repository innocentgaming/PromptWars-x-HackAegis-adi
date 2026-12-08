"""Comprehensive PRD acceptance test suite for MediGrid AI backend."""

from __future__ import annotations

import pytest
from app.main import app
from app.store import store
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _reset_store() -> None:
    store.reset_demo()


def _auth_header(client: TestClient, role: str, name: str = "TestOperator") -> dict[str, str]:
    resp = client.post("/api/auth/session", json={"role": role, "actor_name": name})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_health_password_login_and_rbac() -> None:
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["service"] == "medigrid-ai"
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"

    # Unauthenticated & invalid login rejected
    assert client.get("/api/network/overview").status_code == 401
    assert (
        client.post("/api/auth/login", json={"username": "sysadmin", "password": "wrong"}).status_code
        == 401
    )

    # Valid PBKDF2-verified login works
    login_resp = client.post(
        "/api/auth/login", json={"username": "analyst", "password": "medigrid-demo"}
    )
    assert login_resp.status_code == 200
    analyst_headers = {"Authorization": f"Bearer {login_resp.json()['token']}"}

    # Analyst cannot reset demo or approve transfers
    assert client.post("/api/demo/reset", headers=analyst_headers).status_code == 403
    assert (
        client.post(
            "/api/transfers/TRF-NONE/decide",
            json={"decision": "approve"},
            headers=analyst_headers,
        ).status_code
        == 403
    )


def test_hospital_patient_appointment_and_blood_bank_workflows() -> None:
    client = TestClient(app)
    admin_headers = _auth_header(client, "system_admin", "SysAdmin")
    doc_headers = _auth_header(client, "doctor", "Dr. Nair")

    # Hospital registration & capacity update with freshness
    hosp = client.post(
        "/api/hospitals",
        headers=admin_headers,
        json={
            "name": "Riverbend Care Hospital",
            "city_zone": "River Zone",
            "icu_beds_total": 10,
            "icu_beds_available": 4,
            "er_beds_total": 16,
            "er_beds_available": 8,
        },
    )
    assert hosp.status_code == 201
    fac_id = hosp.json()["id"]

    cap = client.patch(
        f"/api/hospitals/{fac_id}/capacity",
        headers=admin_headers,
        json={"icu_beds_available": 3, "er_beds_available": 7, "availability_source": "verified"},
    )
    assert cap.status_code == 200
    assert cap.json()["availability_source"] == "verified"

    # Patient & appointment lifecycle
    pat = client.post(
        "/api/patients",
        headers=doc_headers,
        json={"alias": "Synthetic-Test-Pat", "blood_group": "O-", "assigned_facility_id": fac_id},
    )
    assert pat.status_code == 201
    apt = client.post(
        "/api/appointments",
        headers=doc_headers,
        json={
            "patient_id": pat.json()["id"],
            "facility_id": fac_id,
            "department": "Neurology",
            "scheduled_for": "2026-12-12 09:00",
        },
    )
    assert apt.status_code == 201
    cancelled = client.post(f"/api/appointments/{apt.json()['id']}/cancel", headers=doc_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Blood bank request requires explicit human verification
    blr = client.post(
        "/api/blood-bank/requests",
        headers=doc_headers,
        json={"facility_id": fac_id, "blood_group": "O-", "units": 3},
    )
    assert blr.status_code == 201
    assert blr.json()["compatibility_verified_by_human"] is False
    approved_blr = client.post(
        f"/api/blood-bank/requests/{blr.json()['id']}/approve", headers=doc_headers
    )
    assert approved_blr.status_code == 200
    assert approved_blr.json()["compatibility_verified_by_human"] is True


def test_emergency_routing_ml_baseline_and_milp_constraints() -> None:
    client = TestClient(app)
    coord_headers = _auth_header(client, "emergency_coordinator", "Coord")
    inv_headers = _auth_header(client, "inventory_manager", "InvMgr")

    em = client.post(
        "/api/emergencies",
        headers=coord_headers,
        json={
            "patient_alias": "Trauma-Test",
            "condition": "Severe Hemorrhage",
            "severity": "critical",
            "required_item_id": "BLOOD-ON",
            "required_units": 4,
            "origin_x": 74.0,
            "origin_y": 36.0,
        },
    )
    assert em.status_code == 201
    assert em.json()["assigned_facility_id"] != "FAC-EAST"
    assert em.json()["facility_availability_source"] in {"verified", "reported", "unknown"}

    overview = client.get("/api/network/overview", headers=inv_headers).json()
    # FEFO batches sorted earliest expiry first
    expiries = [b["expiry_days"] for b in overview["batches"]]
    assert expiries == sorted(expiries)

    # ML forecasts include baseline comparison & anomaly investigation note
    for fc in overview["forecasts"]:
        assert fc["ci_90_low"] <= fc["days_remaining"] <= fc["ci_90_high"]
        assert fc["baseline_mae"] >= 0.0
        assert "not proof" in fc["anomaly_note"] or "expected" in fc["anomaly_note"]

    # MILP transfer preserves donor safety stock
    trf = overview["transfers"][0]
    assert trf["cold_chain_verified"] is True
    assert trf["fefo_expiry_days"] > 7
    dec = client.post(
        f"/api/transfers/{trf['id']}/decide",
        headers=inv_headers,
        json={"decision": "approve", "note": "Verified"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"

    donor_batches = [
        b
        for b in store.batches
        if b.facility_id == trf["from_facility_id"] and b.item_id == trf["item_id"]
    ]
    assert sum(b.quantity for b in donor_batches) >= donor_batches[0].safety_stock


def test_non_mutating_what_if_simulation_orchestrator_and_export() -> None:
    client = TestClient(app)
    analyst_headers = _auth_header(client, "analyst", "Analyst")

    before_surge = store.facilities["FAC-EAST"].surge_multiplier
    before_icu = store.facilities["FAC-EAST"].icu_beds_available

    sim = client.post(
        "/api/simulations/what-if",
        headers=analyst_headers,
        json={
            "target_facility_id": "FAC-EAST",
            "demand_surge_multiplier": 2.5,
            "supply_delay_days": 3,
            "bed_reduction_pct": 50,
        },
    )
    assert sim.status_code == 200
    data = sim.json()
    assert "HYPOTHETICAL SIMULATION" in data["hypothetical_label"]
    # Production records MUST remain unmodified
    assert store.facilities["FAC-EAST"].surge_multiplier == before_surge
    assert store.facilities["FAC-EAST"].icu_beds_available == before_icu

    brief = client.post(
        "/api/orchestrator/brief",
        headers=analyst_headers,
        json={"question": "Top cold-chain priority?"},
    )
    assert brief.status_code == 200
    assert len(brief.json()["agent_reports"]) == 5
    assert "AI recommends" in brief.json()["safety_notice"]

    export = client.get("/api/reports/export", headers=analyst_headers)
    assert export.status_code == 200
    assert export.json()["report_title"].startswith("MediGrid AI")
