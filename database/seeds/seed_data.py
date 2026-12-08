"""Idempotent synthetic seed helper for MediGrid AI Phase 2."""

from __future__ import annotations

import base64
import hashlib
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from database.connection import Base, SessionLocal, engine
from database.models import (
    AmbulanceModel,
    AppointmentModel,
    BloodInventoryModel,
    HospitalModel,
    InventoryBatchModel,
    MedicineModel,
    PatientModel,
    UserModel,
)


def _hash_pw(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{base64.b64encode(salt).decode('ascii')}${base64.b64encode(digest).decode('ascii')}"


def seed_database(db: Session) -> None:
    """Create tables and insert synthetic baseline records if empty."""
    Base.metadata.create_all(bind=engine)
    if db.query(HospitalModel).count() > 0:
        return

    now = datetime.now(UTC).isoformat()
    today = datetime.now(UTC).date()

    users = [
        UserModel(
            id="USR-SYSADMIN",
            username="sysadmin",
            full_name="System Administrator",
            password_hash=_hash_pw("medigrid-demo"),
            role="system_admin",
            organization_id="ORG-ALL",
            created_at=now,
        ),
        UserModel(
            id="USR-HOSPADMIN",
            username="hospadmin",
            full_name="Metro Central Admin",
            password_hash=_hash_pw("medigrid-demo"),
            role="hospital_admin",
            organization_id="ORG-METRO",
            created_at=now,
        ),
        UserModel(
            id="USR-DOCTOR",
            username="doctor",
            full_name="Dr. Priya Nair",
            password_hash=_hash_pw("medigrid-demo"),
            role="doctor",
            organization_id="ORG-METRO",
            created_at=now,
        ),
        UserModel(
            id="USR-COORD",
            username="coordinator",
            full_name="Emergency Coordinator",
            password_hash=_hash_pw("medigrid-demo"),
            role="emergency_coordinator",
            organization_id="ORG-METRO",
            created_at=now,
        ),
        UserModel(
            id="USR-INV",
            username="inventory",
            full_name="Inventory Manager",
            password_hash=_hash_pw("medigrid-demo"),
            role="inventory_manager",
            organization_id="ORG-METRO",
            created_at=now,
        ),
        UserModel(
            id="USR-ANALYST",
            username="analyst",
            full_name="Operations Analyst",
            password_hash=_hash_pw("medigrid-demo"),
            role="analyst",
            organization_id="ORG-METRO",
            created_at=now,
        ),
    ]
    db.add_all(users)

    hospitals = [
        HospitalModel(
            id="FAC-CENTRAL",
            organization_id="ORG-METRO",
            name="Metro Central Trauma",
            city_zone="Central Hub",
            x=48.0,
            y=46.0,
            icu_beds_total=24,
            icu_beds_available=5,
            er_beds_total=32,
            er_beds_available=11,
            cold_chain_capable=True,
            availability_source="verified",
            last_updated_at=now,
        ),
        HospitalModel(
            id="FAC-NORTH",
            organization_id="ORG-METRO",
            name="Northside General Hospital",
            city_zone="North District",
            x=28.0,
            y=22.0,
            icu_beds_total=18,
            icu_beds_available=9,
            er_beds_total=26,
            er_beds_available=15,
            cold_chain_capable=True,
            availability_source="verified",
            last_updated_at=now,
        ),
        HospitalModel(
            id="FAC-EAST",
            organization_id="ORG-EAST",
            name="Eastvale Community Clinic",
            city_zone="East Corridor",
            x=78.0,
            y=34.0,
            icu_beds_total=12,
            icu_beds_available=2,
            er_beds_total=18,
            er_beds_available=4,
            cold_chain_capable=True,
            availability_source="reported",
            last_updated_at=now,
        ),
    ]
    db.add_all(hospitals)
    db.flush()

    db.add(
        PatientModel(
            id="PAT-101",
            organization_id="ORG-METRO",
            alias="Synthetic-Patient-A",
            age_group="Adult (30-45)",
            blood_group="O-",
            assigned_facility_id="FAC-CENTRAL",
            status="active",
            created_at=now,
            updated_at=now,
        )
    )
    db.flush()
    db.add(
        AppointmentModel(
            id="APT-201",
            organization_id="ORG-METRO",
            patient_id="PAT-101",
            facility_id="FAC-CENTRAL",
            department="Endocrinology",
            scheduled_for="2026-12-10 10:00",
            status="scheduled",
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        AmbulanceModel(
            id="AMB-01",
            organization_id="ORG-METRO",
            callsign="MediGrid-Alpha",
            status="idle",
            x=44.0,
            y=50.0,
        )
    )
    db.add(
        BloodInventoryModel(
            id="BLI-01",
            facility_id="FAC-CENTRAL",
            blood_group="O-",
            units_available=14,
            expiry_date=(today + timedelta(days=18)).isoformat(),
            updated_at=now,
        )
    )

    db.add_all(
        [
            MedicineModel(
                item_id="INSULIN",
                item_name="Insulin Glargine (100U/mL)",
                category="medicine",
                unit="vials",
                supplier="BioCold Pharma",
                storage_requirement="2-8C Cold Chain",
                cold_chain_required=True,
                unit_cost=14.0,
            ),
            MedicineModel(
                item_id="EPINEPHRINE",
                item_name="Epinephrine 1mg/mL Ampoules",
                category="medicine",
                unit="ampoules",
                supplier="CareMed Labs",
                storage_requirement="Room Temp (15-25C)",
                cold_chain_required=False,
                unit_cost=6.5,
            ),
        ]
    )
    db.flush()

    db.add_all(
        [
            InventoryBatchModel(
                batch_id="INS-N01",
                facility_id="FAC-NORTH",
                item_id="INSULIN",
                quantity=20,
                safety_stock=10,
                expiry_date=(today + timedelta(days=15)).isoformat(),
                supplier="BioCold Pharma",
                storage_conditions="2-8C Verified",
            ),
            InventoryBatchModel(
                batch_id="INS-N02",
                facility_id="FAC-NORTH",
                item_id="INSULIN",
                quantity=40,
                safety_stock=10,
                expiry_date=(today + timedelta(days=45)).isoformat(),
                supplier="BioCold Pharma",
                storage_conditions="2-8C Verified",
            ),
        ]
    )
    db.commit()


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_database(session)
        print("Seeded Phase 2 MediGrid AI database.")
    finally:
        session.close()
