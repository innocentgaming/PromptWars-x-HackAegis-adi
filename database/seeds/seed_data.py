"""Idempotent synthetic seed helper for MediGrid AI."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from database.connection import Base, SessionLocal, engine
from database.models import HospitalModel, InventoryBatchModel, PatientModel


def seed_database(db: Session) -> None:
    """Create tables and insert synthetic baseline records if empty."""
    Base.metadata.create_all(bind=engine)
    if db.query(HospitalModel).count() > 0:
        return

    now = datetime.now(UTC).isoformat()
    hospitals = [
        HospitalModel(
            id="FAC-CENTRAL",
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
    ]
    db.add_all(hospitals)
    db.flush()

    db.add(
        PatientModel(
            id="PAT-101",
            alias="Synthetic-Patient-A",
            age_group="Adult (30-45)",
            blood_group="O-",
            assigned_facility_id="FAC-CENTRAL",
            status="active",
            created_at=now,
        )
    )
    db.add(
        InventoryBatchModel(
            batch_id="INS-N02",
            facility_id="FAC-NORTH",
            item_id="INSULIN",
            item_name="Insulin Glargine (100U/mL)",
            category="medicine",
            supplier="BioCold Pharma",
            quantity=76,
            safety_stock=14,
            expiry_days=42,
            cold_chain_required=True,
            unit_cost=14.0,
        )
    )
    db.commit()


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_database(session)
        print("Seeded MediGrid AI synthetic database.")
    finally:
        session.close()
