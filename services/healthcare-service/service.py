"""Healthcare Operations Service — Hospitals, Patients, Emergencies."""

from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import HospitalModel, PatientModel


def list_hospitals(db: Session) -> list[HospitalModel]:
    """Return all registered hospitals ordered by name."""
    return list(db.query(HospitalModel).order_by(HospitalModel.name.asc()).all())


def list_patients(db: Session) -> list[PatientModel]:
    """Return synthetic patients ordered by ID."""
    return list(db.query(PatientModel).order_by(PatientModel.id.asc()).all())
