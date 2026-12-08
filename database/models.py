"""Unified SQLAlchemy ORM models for MediGrid AI."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .connection import Base


class HospitalModel(Base):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city_zone: Mapped[str] = mapped_column(String(64), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(32), default="+91-11-4000-0100")
    x: Mapped[float] = mapped_column(Float, default=50.0)
    y: Mapped[float] = mapped_column(Float, default=50.0)
    icu_beds_total: Mapped[int] = mapped_column(Integer, default=10)
    icu_beds_available: Mapped[int] = mapped_column(Integer, default=5)
    er_beds_total: Mapped[int] = mapped_column(Integer, default=15)
    er_beds_available: Mapped[int] = mapped_column(Integer, default=8)
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, default=True)
    availability_source: Mapped[str] = mapped_column(String(24), default="verified")
    last_updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class PatientModel(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    alias: Mapped[str] = mapped_column(String(80), nullable=False)
    age_group: Mapped[str] = mapped_column(String(40), nullable=False)
    blood_group: Mapped[str] = mapped_column(String(8), nullable=False)
    assigned_facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active")
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)


class InventoryBatchModel(Base):
    __tablename__ = "inventory_batches"

    batch_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(40), nullable=False)
    item_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(24), default="medicine")
    supplier: Mapped[str] = mapped_column(String(80), default="Verified Supplier")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    safety_stock: Mapped[int] = mapped_column(Integer, default=10)
    expiry_days: Mapped[int] = mapped_column(Integer, default=30)
    cold_chain_required: Mapped[bool] = mapped_column(Boolean, default=False)
    unit_cost: Mapped[float] = mapped_column(Float, default=10.0)


class AuditEventModel(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
