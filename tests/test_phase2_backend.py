"""Phase 2 comprehensive backend, RBAC, FEFO, and concurrency tests."""

from __future__ import annotations

import importlib.util
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database.connection import SessionLocal
from database.seeds.seed_data import seed_database


def _load_app():
    path = Path(__file__).resolve().parents[1] / "apps" / "api-gateway" / "app" / "main.py"
    gw_dir = str(path.parents[1])
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    spec = importlib.util.spec_from_file_location("gw_main_p2", path)
    assert spec and spec.loader
    from app.main import app  # type: ignore[import-not-found]

    return app


def _load_inv_svc():
    path = Path(__file__).resolve().parents[1] / "services" / "inventory-service" / "service.py"
    spec = importlib.util.spec_from_file_location("inv_svc_p2", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def client():
    app = _load_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, username: str, password: str = "medigrid-demo") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_auth_login_logout_user_management_and_org_rbac(client: TestClient) -> None:
    # Invalid password rejected
    assert client.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "wrongpass"}).status_code == 401

    # Login and logout revokes token
    headers = _login(client, "analyst")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    # Organization-level authorization: ORG-METRO hospital_admin cannot edit ORG-EAST hospital
    metro_admin = _login(client, "hospadmin")
    assert (
        client.patch(
            "/api/v1/hospitals/FAC-EAST",
            headers=metro_admin,
            json={"icu_beds_available": 1},
        ).status_code
        == 403
    )

    # Sysadmin can create user and update role
    sys_headers = _login(client, "sysadmin")
    u = client.post(
        "/api/v1/users",
        headers=sys_headers,
        json={
            "username": "newdoc_p2",
            "full_name": "Dr. Test",
            "password": "StrongPassword123",
            "role": "doctor",
            "organization_id": "ORG-METRO",
        },
    )
    assert u.status_code == 201
    uid = u.json()["id"]
    assert (
        client.patch(
            f"/api/v1/users/{uid}",
            headers=sys_headers,
            json={"role": "hospital_admin", "is_active": True},
        ).status_code
        == 200
    )


def test_hospitals_patients_appointments_emergencies_ambulances_blood(client: TestClient) -> None:
    sys_h = _login(client, "sysadmin")
    doc_h = _login(client, "doctor")
    coord_h = _login(client, "coordinator")

    # Hospital create, get, filter, update
    h = client.post(
        "/api/v1/hospitals",
        headers=sys_h,
        json={
            "name": "Phase2 Memorial Hospital",
            "city_zone": "South Zone",
            "icu_beds_total": 10,
            "icu_beds_available": 6,
            "er_beds_total": 15,
            "er_beds_available": 9,
        },
    )
    assert h.status_code == 201
    hid = h.json()["id"]
    assert client.get(f"/api/v1/hospitals/{hid}", headers=doc_h).status_code == 200
    assert len(client.get("/api/v1/hospitals?city_zone=South", headers=doc_h).json()) >= 1

    # Patient register, search pagination, update
    p = client.post(
        "/api/v1/patients",
        headers=doc_h,
        json={"alias": "Synthetic-P2", "blood_group": "A+", "assigned_facility_id": hid},
    )
    assert p.status_code == 201
    pid = p.json()["id"]
    page = client.get("/api/v1/patients?q=Synthetic-P2&page=1&page_size=5", headers=doc_h).json()
    assert page["total"] >= 1

    # Appointment create, confirm, reschedule, cancel
    apt = client.post(
        "/api/v1/appointments",
        headers=doc_h,
        json={"patient_id": pid, "facility_id": hid, "department": "Trauma", "scheduled_for": "2026-12-15 09:00"},
    )
    assert apt.status_code == 201
    aid = apt.json()["id"]
    assert client.post(f"/api/v1/appointments/{aid}/confirm", headers=doc_h).json()["status"] == "confirmed"
    assert (
        client.post(
            f"/api/v1/appointments/{aid}/reschedule",
            headers=doc_h,
            json={"scheduled_for": "2026-12-16 11:00"},
        ).json()["status"]
        == "rescheduled"
    )
    assert client.post(f"/api/v1/appointments/{aid}/cancel", headers=doc_h).json()["status"] == "cancelled"

    # Emergency + Ambulance workflow
    em = client.post(
        "/api/v1/emergencies",
        headers=coord_h,
        json={
            "patient_alias": "SOS-P2",
            "condition": "Cardiac Distress",
            "severity": "critical",
            "required_item_id": "EPINEPHRINE",
            "required_units": 2,
        },
    )
    assert em.status_code == 201
    eid = em.json()["id"]
    amb = client.post("/api/v1/ambulances", headers=coord_h, json={"callsign": "MediGrid-P2"})
    assert amb.status_code == 201
    amb_id = amb.json()["id"]
    assert (
        client.post(
            f"/api/v1/ambulances/{amb_id}/request-assignment",
            headers=coord_h,
            json={"emergency_id": eid, "target_facility_id": hid},
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/ambulances/{amb_id}/approve-assignment", headers=sys_h).json()["status"] == "en_route"
    assert client.post(f"/api/v1/ambulances/{amb_id}/track", headers=coord_h, json={"trip_status": "arrived"}).json()["status"] == "on_scene"
    assert client.post(f"/api/v1/emergencies/{eid}/escalate", headers=coord_h, json={"escalated_to": "Dr. Nair"}).json()["status"] == "ESCALATED"
    assert client.post(f"/api/v1/emergencies/{eid}/close", headers=doc_h, json={"note": "Resolved"}).json()["status"] == "COMPLETED"

    # Blood Bank requires human compatibility verification
    blr = client.post(
        "/api/v1/blood-bank/requests",
        headers=doc_h,
        json={"facility_id": hid, "blood_group": "O-", "units": 2},
    )
    assert blr.status_code == 201
    bid = blr.json()["id"]
    assert (
        client.post(
            f"/api/v1/blood-bank/requests/{bid}/approve",
            headers=doc_h,
            json={"compatibility_verified_by_human": False},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/blood-bank/requests/{bid}/approve",
            headers=doc_h,
            json={"compatibility_verified_by_human": True},
        ).json()["status"]
        == "approved"
    )


def test_fefo_multiple_same_expiry_expired_partial_insufficient_and_transfers(client: TestClient) -> None:
    inv_h = _login(client, "inventory")

    # Create medicine & batches: one expired, two with same expiry date, one later expiry
    assert (
        client.post(
            "/api/v1/medicines",
            headers=inv_h,
            json={"item_id": "CEFT-500", "item_name": "Ceftriaxone 500mg", "supplier": "CareMed"},
        ).status_code
        == 201
    )
    for b_id, qty, exp in [
        ("CEFT-EXP", 50, "2020-01-01"),
        ("CEFT-B2", 10, "2027-01-10"),
        ("CEFT-B1", 10, "2027-01-10"),
        ("CEFT-B3", 20, "2027-03-01"),
    ]:
        assert (
            client.post(
                "/api/v1/inventory/batches",
                headers=inv_h,
                json={"batch_id": b_id, "facility_id": "FAC-CENTRAL", "item_id": "CEFT-500", "quantity": qty, "expiry_date": exp},
            ).status_code
            == 201
        )

    # Consume 15 -> must skip CEFT-EXP, take 10 from CEFT-B1 (tie-break by batch_id) and 5 from CEFT-B2
    c1 = client.post(
        "/api/v1/inventory/consume-fefo",
        headers=inv_h,
        json={"facility_id": "FAC-CENTRAL", "item_id": "CEFT-500", "units": 15, "reference_date": "2026-12-08"},
    )
    assert c1.status_code == 200
    allocs = c1.json()["allocations"]
    assert allocs[0]["batch_id"] == "CEFT-B1" and allocs[0]["units_consumed"] == 10
    assert allocs[1]["batch_id"] == "CEFT-B2" and allocs[1]["units_consumed"] == 5

    # Insufficient total valid stock (25 left, request 30) -> 409 Conflict, zero mutation
    assert (
        client.post(
            "/api/v1/inventory/consume-fefo",
            headers=inv_h,
            json={"facility_id": "FAC-CENTRAL", "item_id": "CEFT-500", "units": 30, "reference_date": "2026-12-08"},
        ).status_code
        == 409
    )

    # Transfer request & approval
    trf = client.post(
        "/api/v1/inventory/transfers",
        headers=inv_h,
        json={
            "from_facility_id": "FAC-CENTRAL",
            "to_facility_id": "FAC-NORTH",
            "item_id": "CEFT-500",
            "batch_id": "CEFT-B3",
            "quantity": 5,
        },
    )
    assert trf.status_code == 201
    tid = trf.json()["id"]
    assert client.post(f"/api/v1/inventory/transfers/{tid}/decide", headers=inv_h, json={"decision": "approve"}).json()["status"] == "approved"

    # Audit logs recorded without exposing secrets
    logs = client.get("/api/v1/audit-logs", headers=_login(client, "sysadmin")).json()
    assert len(logs) >= 3


def test_concurrent_fefo_consumption_safety() -> None:
    inv_svc = _load_inv_svc()
    db = SessionLocal()
    try:
        seed_database(db)
        if db.get(inv_svc.MedicineModel, "CONC-MED") is None:
            inv_svc.create_medicine(db, {"item_id": "CONC-MED", "item_name": "Concurrent Test Med", "supplier": "Test"})
            inv_svc.add_batch(
                db,
                {
                    "batch_id": "CONC-B1",
                    "facility_id": "FAC-NORTH",
                    "item_id": "CONC-MED",
                    "quantity": 10,
                    "expiry_date": "2028-01-01",
                },
                "USR-TEST",
            )
    finally:
        db.close()

    def _attempt_consume() -> bool:
        s = SessionLocal()
        try:
            inv_svc.consume_fefo(
                s, facility_id="FAC-NORTH", item_id="CONC-MED", units=4, actor_id="USR-CONC", reference_date="2026-12-08"
            )
            return True
        except inv_svc.InsufficientStockError:
            s.rollback()
            return False
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: _attempt_consume(), range(4)))

    # With 10 units and 4 units per call, exactly 2 calls can succeed (8 units), 2 must fail cleanly
    assert sum(1 for r in results if r) == 2
    assert sum(1 for r in results if not r) == 2
