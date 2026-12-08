"""Normalized relational SQLAlchemy 2.0 ORM models for MediGrid AI (Phase 2)."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .connection import Base


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)


class RevokedTokenModel(Base):
    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    revoked_at: Mapped[str] = mapped_column(String(48), nullable=False)


class HospitalModel(Base):
    __tablename__ = "hospitals"
    __table_args__ = (
        CheckConstraint("icu_beds_total >= 0", name="ck_hosp_icu_total"),
        CheckConstraint("icu_beds_available >= 0 AND icu_beds_available <= icu_beds_total", name="ck_hosp_icu_avail"),
        CheckConstraint("er_beds_total >= 0", name="ck_hosp_er_total"),
        CheckConstraint("er_beds_available >= 0 AND er_beds_available <= er_beds_total", name="ck_hosp_er_avail"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    city_zone: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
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
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    alias: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    age_group: Mapped[str] = mapped_column(String(40), nullable=False)
    blood_group: Mapped[str] = mapped_column(String(8), nullable=False)
    assigned_facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="active", index=True)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class AppointmentModel(Base):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(64), nullable=False)
    scheduled_for: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", index=True)
    history_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class AmbulanceModel(Base):
    __tablename__ = "ambulances"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    callsign: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="idle", index=True)
    x: Mapped[float] = mapped_column(Float, default=50.0)
    y: Mapped[float] = mapped_column(Float, default=50.0)
    assigned_emergency_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_facility_id: Mapped[str | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True)
    trip_status: Mapped[str] = mapped_column(String(32), default="standby")
    history_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)


class EmergencyRequestModel(Base):
    __tablename__ = "emergencies"
    __table_args__ = (CheckConstraint("required_units > 0", name="ck_em_units_pos"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    patient_alias: Mapped[str] = mapped_column(String(80), nullable=False)
    condition: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    required_item_id: Mapped[str] = mapped_column(String(40), nullable=False)
    required_units: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_facility_id: Mapped[str | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True)
    facility_availability_source: Mapped[str] = mapped_column(String(24), default="unknown")
    ambulance_id: Mapped[str | None] = mapped_column(ForeignKey("ambulances.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="CREATED", index=True)
    escalated_to: Mapped[str | None] = mapped_column(String(80), nullable=True)
    approval_note: Mapped[str] = mapped_column(String(240), default="")
    timeline_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class BloodInventoryModel(Base):
    __tablename__ = "blood_inventory"
    __table_args__ = (
        UniqueConstraint("facility_id", "blood_group", "expiry_date", name="uq_blood_fac_grp_exp"),
        CheckConstraint("units_available >= 0", name="ck_blood_units_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    blood_group: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    units_available: Mapped[int] = mapped_column(Integer, nullable=False)
    expiry_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class BloodRequestModel(Base):
    __tablename__ = "blood_requests"
    __table_args__ = (CheckConstraint("units > 0", name="ck_blood_req_pos"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default="ORG-REGIONAL")
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    blood_group: Mapped[str] = mapped_column(String(8), nullable=False)
    units: Mapped[int] = mapped_column(Integer, nullable=False)
    clinical_note: Mapped[str] = mapped_column(String(200), default="")
    compatibility_verified_by_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_verification", index=True)
    approved_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)


class MedicineModel(Base):
    __tablename__ = "medicines"
    __table_args__ = (CheckConstraint("unit_cost >= 0", name="ck_med_cost_nonneg"),)

    item_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    item_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(24), default="vials", nullable=False)
    supplier: Mapped[str] = mapped_column(String(80), nullable=False)
    storage_requirement: Mapped[str] = mapped_column(String(64), default="Room Temp (15-25C)")
    cold_chain_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)


class InventoryBatchModel(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_batch_qty_nonneg"),
        CheckConstraint("reserved_quantity >= 0", name="ck_batch_res_nonneg"),
        CheckConstraint("safety_stock >= 0", name="ck_batch_safety_nonneg"),
        Index("ix_batch_fefo", "facility_id", "item_id", "expiry_date"),
    )

    batch_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("medicines.item_id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    safety_stock: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    expiry_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    supplier: Mapped[str] = mapped_column(String(80), default="Verified Supplier")
    storage_conditions: Mapped[str] = mapped_column(String(64), default="Standard")


class StockMovementModel(Base):
    __tablename__ = "stock_movements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("medicines.item_id"), nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("inventory_batches.batch_id"), nullable=False)
    movement_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str] = mapped_column(String(240), default="")
    created_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class TransferRequestModel(Base):
    __tablename__ = "transfer_requests"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_trf_qty_pos"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    from_facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    to_facility_id: Mapped[str] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    item_id: Mapped[str] = mapped_column(ForeignKey("medicines.item_id"), nullable=False)
    batch_id: Mapped[str] = mapped_column(ForeignKey("inventory_batches.batch_id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    requested_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str] = mapped_column(String(240), default="")
    created_at: Mapped[str] = mapped_column(String(48), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(48), nullable=False)


class AuditEventModel(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_resource: Mapped[str] = mapped_column(String(80), nullable=False)
    request_id: Mapped[str] = mapped_column(String(32), nullable=False)
    result: Mapped[str] = mapped_column(String(24), nullable=False)
    approval_info: Mapped[str] = mapped_column(Text, default="")


class PredictionLogModel(Base):
    __tablename__ = "prediction_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    facility_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    item_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    predicted_daily_burn: Mapped[float] = mapped_column(Float, nullable=False)
    days_remaining: Mapped[float] = mapped_column(Float, nullable=False)
    model_used: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    holdout_mae: Mapped[float] = mapped_column(Float, nullable=False)
    generated_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class AnomalyRecordModel(Base):
    __tablename__ = "anomaly_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    facility_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    item_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    features_json: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    investigation_status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    investigation_note: Mapped[str] = mapped_column(String(240), default="")
    detected_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class OptimizationRecordModel(Base):
    __tablename__ = "optimization_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    from_facility_id: Mapped[str] = mapped_column(String(32), nullable=False)
    to_facility_id: Mapped[str] = mapped_column(String(32), nullable=False)
    item_id: Mapped[str] = mapped_column(String(40), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    objective_value: Mapped[float] = mapped_column(Float, nullable=False)
    solver_status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class ApprovalRecordModel(Base):
    __tablename__ = "approval_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class AgentExecutionLogModel(Base):
    __tablename__ = "agent_execution_logs"

    trace_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    query_summary: Mapped[str] = mapped_column(String(240), nullable=False)
    agents_executed: Mapped[str] = mapped_column(String(200), nullable=False)
    synthesis_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)


class SimulationRunModel(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_facility_id: Mapped[str] = mapped_column(String(32), nullable=False)
    assumptions_json: Mapped[str] = mapped_column(Text, nullable=False)
    baseline_critical: Mapped[int] = mapped_column(Integer, nullable=False)
    simulated_critical: Mapped[int] = mapped_column(Integer, nullable=False)
    scenario_seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    created_at: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
