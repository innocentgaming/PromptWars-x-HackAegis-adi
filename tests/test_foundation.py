"""Phase 1 Foundation Verification Tests for MediGrid AI."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from database.connection import check_db_health

_CONTRACTS_DIR = str(Path(__file__).resolve().parents[1] / "packages" / "api-contracts")
if _CONTRACTS_DIR not in sys.path:
    sys.path.insert(0, _CONTRACTS_DIR)

from schemas import HospitalSchema, PatientSchema, UserRole  # noqa: E402


def _load_gateway_app():
    path = Path(__file__).resolve().parents[1] / "apps" / "api-gateway" / "app" / "main.py"
    spec = importlib.util.spec_from_file_location("gateway_main", path)
    assert spec and spec.loader
    # Ensure package-relative imports resolve via sys.path
    import sys

    gw_dir = str(path.parents[1])
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    from app.main import app  # type: ignore[import-not-found]

    return app


def test_health_and_database_connectivity() -> None:
    app = _load_gateway_app()
    with TestClient(app) as client:
        liveness = client.get("/health")
        assert liveness.status_code == 200
        assert liveness.json()["status"] == "healthy"
        assert "x-request-id" in liveness.headers
        assert liveness.headers.get("x-content-type-options") == "nosniff"

        readiness = client.get("/health/db")
        assert readiness.status_code == 200
        assert readiness.json()["database"] == "connected"
    assert check_db_health() is True


def test_standard_error_envelope_and_rbac() -> None:
    app = _load_gateway_app()
    with TestClient(app) as client:
        unauth = client.get("/api/v1/hospitals")
        assert unauth.status_code == 401
        body = unauth.json()
        assert "error" in body
        assert body["error"]["code"] == "HTTP_401"
        assert body["error"]["request_id"].startswith("req_")

        # Analyst cannot read patients endpoint
        sess = client.post(
            "/api/v1/auth/session",
            json={"role": UserRole.ANALYST.value, "actor_name": "Analyst"},
        )
        assert sess.status_code == 200
        analyst_headers = {"Authorization": f"Bearer {sess.json()['token']}"}
        assert client.get("/api/v1/patients", headers=analyst_headers).status_code == 403

        # Doctor can read seeded synthetic patients & hospitals
        doc_sess = client.post(
            "/api/v1/auth/session",
            json={"role": UserRole.DOCTOR.value, "actor_name": "Dr. Nair"},
        )
        doc_headers = {"Authorization": f"Bearer {doc_sess.json()['token']}"}
        hospitals = client.get("/api/v1/hospitals", headers=doc_headers)
        assert hospitals.status_code == 200
        assert len(hospitals.json()) >= 2
        patients = client.get("/api/v1/patients", headers=doc_headers)
        assert patients.status_code == 200
        assert len(patients.json()) >= 1


def test_safety_scope_guard_and_contracts() -> None:
    app = _load_gateway_app()
    with TestClient(app) as client:
        blocked = client.post(
            "/api/v1/auth/session",
            json={"role": "doctor", "actor_name": "diagnose patient"},
        )
        assert blocked.status_code == 400
        assert blocked.json()["error"]["code"] == "SAFETY_SCOPE_VIOLATION"

    # Validate shared Pydantic contracts
    h = HospitalSchema(
        id="FAC-1",
        organization_id="ORG-METRO",
        name="Test Hospital",
        city_zone="Central",
        contact_phone="+91-11-4000-0100",
        x=50,
        y=50,
        icu_beds_total=10,
        icu_beds_available=4,
        er_beds_total=15,
        er_beds_available=8,
        cold_chain_capable=True,
        availability_source="verified",
        last_updated_at="2026-12-08T00:00:00Z",
    )
    p = PatientSchema(
        id="PAT-1",
        organization_id="ORG-METRO",
        alias="Synthetic-1",
        age_group="Adult",
        blood_group="O-",
        assigned_facility_id=h.id,
        status="active",
        created_at="2026-12-08T00:00:00Z",
        updated_at="2026-12-08T00:00:00Z",
    )
    assert p.assigned_facility_id == h.id
