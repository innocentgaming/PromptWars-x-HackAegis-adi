"""Phase 3 Backend AI & Complete 10-Journey Acceptance Tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _load_app():
    path = Path(__file__).resolve().parents[1] / "apps" / "api-gateway" / "app" / "main.py"
    gw_dir = str(path.parents[1])
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    spec = importlib.util.spec_from_file_location("gw_main_p3", path)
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


def test_ten_acceptance_journeys_end_to_end(client: TestClient) -> None:
    # 1. Login -> dashboard data
    sys_h = _login(client, "sysadmin")
    assert len(client.get("/api/v1/hospitals", headers=sys_h).json()) >= 2

    # 2. Create hospital -> view hospital
    h = client.post(
        "/api/v1/hospitals",
        headers=sys_h,
        json={
            "name": "Journey3 Medical Center",
            "city_zone": "West Hub",
            "icu_beds_total": 10,
            "icu_beds_available": 5,
            "er_beds_total": 20,
            "er_beds_available": 10,
        },
    )
    assert h.status_code == 201
    hid = h.json()["id"]
    assert client.get(f"/api/v1/hospitals/{hid}", headers=sys_h).status_code == 200

    # 3. Register patient -> create appointment -> list appointments
    p = client.post(
        "/api/v1/patients",
        headers=sys_h,
        json={"alias": "Journey3-Pat", "blood_group": "O-", "assigned_facility_id": hid},
    )
    assert p.status_code == 201
    apt = client.post(
        "/api/v1/appointments",
        headers=sys_h,
        json={"patient_id": p.json()["id"], "facility_id": hid, "department": "ICU", "scheduled_for": "2026-12-20 09:00"},
    )
    assert apt.status_code == 201
    assert len(client.get("/api/v1/appointments", headers=sys_h).json()) >= 1

    # 4. Create emergency request -> review readiness
    em = client.post(
        "/api/v1/emergencies",
        headers=sys_h,
        json={
            "patient_alias": "Journey3-SOS",
            "condition": "Trauma Support",
            "severity": "critical",
            "required_item_id": "INSULIN",
            "required_units": 2,
        },
    )
    assert em.status_code == 201
    assert len(client.get("/api/v1/emergencies", headers=sys_h).json()) >= 1

    # 5. Request ambulance assignment -> authorized approval
    ambs = client.get("/api/v1/ambulances", headers=sys_h).json()
    amb_id = ambs[0]["id"]
    assert (
        client.post(
            f"/api/v1/ambulances/{amb_id}/request-assignment",
            headers=sys_h,
            json={"emergency_id": em.json()["id"], "target_facility_id": hid},
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/ambulances/{amb_id}/approve-assignment", headers=sys_h).json()["status"] == "en_route"

    # 6 & 7. Create medicine batch -> view FEFO inventory
    b = client.post(
        "/api/v1/inventory/batches",
        headers=sys_h,
        json={"batch_id": "J3-INS-LOW", "facility_id": hid, "item_id": "INSULIN", "quantity": 4, "safety_stock": 12, "expiry_date": "2027-02-01"},
    )
    assert b.status_code == 201
    assert any(x["batch_id"] == "J3-INS-LOW" for x in client.get("/api/v1/inventory/batches", headers=sys_h).json())

    # 8. Review AI forecast (ML ensemble + baseline MAE)
    forecasts = client.get("/api/v1/ai/forecasts", headers=sys_h).json()
    assert len(forecasts) >= 1
    assert "baseline_mae" in forecasts[0]

    # 9. Review MILP optimization recommendation & non-mutating What-If simulation
    opts = client.get("/api/v1/ai/optimizations", headers=sys_h).json()
    assert isinstance(opts, list)
    sim = client.post(
        "/api/v1/ai/simulate",
        headers=sys_h,
        json={"target_facility_id": hid, "demand_surge_multiplier": 2.0, "supply_delay_days": 2, "bed_reduction_pct": 20},
    )
    assert sim.status_code == 200
    assert "HYPOTHETICAL SIMULATION" in sim.json()["hypothetical_label"]

    # 10. View audit history
    logs = client.get("/api/v1/audit-logs", headers=sys_h).json()
    assert len(logs) >= 1
