"""Strict Pydantic v2 domain models for MediGrid AI (PRD v1.0)."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class UserRole(str, Enum):
    SYSTEM_ADMIN = "system_admin"
    HOSPITAL_ADMIN = "hospital_admin"
    DOCTOR = "doctor"
    EMERGENCY_COORDINATOR = "emergency_coordinator"
    INVENTORY_MANAGER = "inventory_manager"
    ANALYST = "analyst"


class RiskLevel(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    STABLE = "stable"


class AvailabilityFreshness(str, Enum):
    VERIFIED = "verified"
    REPORTED = "reported"
    UNKNOWN = "unknown"


class EmergencySeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MODERATE = "moderate"


class EmergencyStatus(str, Enum):
    DISPATCHED = "dispatched"
    EN_ROUTE = "en_route"
    ARRIVED = "arrived"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class TransferStatus(str, Enum):
    RECOMMENDED = "recommended"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class MedicineBatch(BaseModel):
    batch_id: str = Field(..., min_length=2, max_length=40)
    facility_id: str
    item_id: str
    item_name: str
    category: Literal["medicine", "blood", "oxygen"]
    supplier: str = Field(default="MediSupply Corp", max_length=80)
    quantity: int = Field(..., ge=0)
    safety_stock: int = Field(..., ge=0)
    daily_burn_base: float = Field(..., gt=0)
    expiry_days: int = Field(..., ge=0)
    cold_chain_required: bool = False
    unit_cost: float = Field(..., ge=0)
    history_30d: list[float] = Field(default_factory=list)


class BatchCreate(BaseModel):
    batch_id: str = Field(..., min_length=2, max_length=40)
    facility_id: str
    item_id: str = Field(..., min_length=2, max_length=40)
    item_name: str = Field(..., min_length=2, max_length=80)
    category: Literal["medicine", "blood", "oxygen"] = "medicine"
    supplier: str = Field(default="Verified Supplier", max_length=80)
    quantity: int = Field(..., ge=1, le=5000)
    safety_stock: int = Field(default=12, ge=0, le=1000)
    daily_burn_base: float = Field(default=3.0, gt=0, le=500)
    expiry_days: int = Field(..., ge=1, le=1095)
    cold_chain_required: bool = False
    unit_cost: float = Field(default=10.0, ge=0)


class BatchConsume(BaseModel):
    batch_id: str
    facility_id: str
    units: int = Field(..., ge=1, le=500)


class Facility(BaseModel):
    id: str
    name: str
    city_zone: str
    contact_phone: str = "+91-11-4000-0100"
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    icu_beds_total: int = Field(..., ge=0)
    icu_beds_available: int = Field(..., ge=0)
    er_beds_total: int = Field(..., ge=0)
    er_beds_available: int = Field(..., ge=0)
    cold_chain_capable: bool = True
    surge_multiplier: float = Field(default=1.0, ge=1.0, le=5.0)
    availability_source: AvailabilityFreshness = AvailabilityFreshness.VERIFIED
    last_updated_at: str = ""


class FacilityCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=80)
    city_zone: str = Field(..., min_length=2, max_length=50)
    contact_phone: str = Field(default="+91-11-4000-0199", max_length=30)
    x: float = Field(default=50.0, ge=0, le=100)
    y: float = Field(default=50.0, ge=0, le=100)
    icu_beds_total: int = Field(..., ge=1, le=500)
    icu_beds_available: int = Field(..., ge=0, le=500)
    er_beds_total: int = Field(..., ge=1, le=500)
    er_beds_available: int = Field(..., ge=0, le=500)
    cold_chain_capable: bool = True


class FacilityCapacityUpdate(BaseModel):
    icu_beds_available: int = Field(..., ge=0, le=500)
    er_beds_available: int = Field(..., ge=0, le=500)
    availability_source: AvailabilityFreshness = AvailabilityFreshness.VERIFIED


class PatientRecord(BaseModel):
    id: str
    alias: str
    age_group: str
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    assigned_facility_id: str
    status: Literal["active", "discharged"] = "active"
    created_at: str


class PatientCreate(BaseModel):
    alias: str = Field(..., min_length=2, max_length=60)
    age_group: str = Field(default="Adult (30-45)", min_length=2, max_length=30)
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"] = "O+"
    assigned_facility_id: str


class AppointmentRecord(BaseModel):
    id: str
    patient_id: str
    patient_alias: str
    facility_id: str
    department: str
    scheduled_for: str
    status: Literal["scheduled", "completed", "cancelled"] = "scheduled"
    created_at: str


class AppointmentCreate(BaseModel):
    patient_id: str
    facility_id: str
    department: str = Field(..., min_length=2, max_length=60)
    scheduled_for: str = Field(..., min_length=4, max_length=40)


class BloodRequestCreate(BaseModel):
    facility_id: str
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    units: int = Field(..., ge=1, le=50)
    clinical_note: str = Field(default="Pending medical staff verification", max_length=200)


class BloodRequestRecord(BaseModel):
    id: str
    facility_id: str
    facility_name: str
    blood_group: str
    units: int
    clinical_note: str
    compatibility_verified_by_human: bool = False
    status: Literal["pending_verification", "approved", "rejected"] = "pending_verification"
    created_at: str


class AmbulanceUnit(BaseModel):
    id: str
    callsign: str
    status: Literal["idle", "en_route", "on_scene"]
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    assigned_emergency_id: str | None = None
    target_facility_id: str | None = None
    eta_minutes: int = Field(default=0, ge=0)
    location_source: str = "Simulated GPS Telemetry"


class EmergencyRequestCreate(BaseModel):
    patient_alias: str = Field(..., min_length=2, max_length=60)
    condition: str = Field(..., min_length=3, max_length=120)
    severity: EmergencySeverity
    required_item_id: str = Field(..., min_length=2, max_length=40)
    required_units: int = Field(default=2, ge=1, le=50)
    origin_x: float = Field(default=50.0, ge=0, le=100)
    origin_y: float = Field(default=50.0, ge=0, le=100)


class EmergencyCase(BaseModel):
    id: str
    patient_alias: str
    condition: str
    severity: EmergencySeverity
    required_item_id: str
    required_units: int
    origin_x: float
    origin_y: float
    assigned_facility_id: str
    assigned_facility_name: str
    facility_availability_source: AvailabilityFreshness
    ambulance_id: str
    eta_minutes: int
    match_score: float
    match_reason: str
    status: EmergencyStatus
    created_at: str


class ForecastResult(BaseModel):
    facility_id: str
    facility_name: str
    item_id: str
    item_name: str
    current_stock: int
    safety_stock: int
    predicted_daily_burn: float
    surge_uplift_pct: float
    days_remaining: float
    ci_90_low: float
    ci_90_high: float
    risk_level: RiskLevel
    is_anomaly: bool
    anomaly_score: float
    anomaly_note: str
    holdout_mae: float
    baseline_mae: float
    holdout_wape: float
    model_used: str
    model_version: str = "medigrid-ml-v1.0"
    generated_at: str = ""


class TransferRecommendation(BaseModel):
    id: str
    from_facility_id: str
    from_facility_name: str
    to_facility_id: str
    to_facility_name: str
    item_id: str
    item_name: str
    batch_id: str
    quantity: int
    estimated_cost: float
    cold_chain_verified: bool
    fefo_expiry_days: int
    urgency_reason: str
    assumptions: str = "Donor retains >=115% safety stock; FEFO >=7d post-transit shelf life."
    status: TransferStatus


class TransferDecision(BaseModel):
    decision: Literal["approve", "reject", "escalate"]
    note: str = Field(default="", max_length=240)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=60)
    password: str = Field(..., min_length=4, max_length=100)


class SessionRequest(BaseModel):
    role: UserRole
    actor_name: str = Field(default="Demo Operator", min_length=2, max_length=60)


class SessionResponse(BaseModel):
    token: str
    role: UserRole
    actor_name: str
    expires_in_seconds: int


class OrchestratorRequest(BaseModel):
    focus_facility_id: str | None = None
    question: str = Field(default="", max_length=300)


class AgentReport(BaseModel):
    agent_name: str
    status: Literal["ok", "degraded"]
    summary: str
    findings: list[str]


class OrchestratorBrief(BaseModel):
    generated_at: str
    synthesis_mode: Literal["gemini-flash", "deterministic-rag"]
    executive_summary: str
    rag_protocols: list[str]
    agent_reports: list[AgentReport]
    recommended_actions: list[str]
    safety_notice: str = "Advisory only: AI recommends; authorized humans decide."


class AuditEntry(BaseModel):
    id: str
    timestamp: str
    actor_role: str
    actor_name: str
    action: str
    detail: str


class WhatIfSimulationRequest(BaseModel):
    target_facility_id: str = "FAC-EAST"
    demand_surge_multiplier: float = Field(default=2.0, ge=1.0, le=4.0)
    supply_delay_days: int = Field(default=2, ge=0, le=14)
    bed_reduction_pct: int = Field(default=20, ge=0, le=80)


class WhatIfSimulationResponse(BaseModel):
    hypothetical_label: str = "HYPOTHETICAL SIMULATION — PRODUCTION DATA UNMODIFIED"
    target_facility_name: str
    baseline_critical_count: int
    simulated_critical_count: int
    simulated_milp_transfers_needed: int
    projected_icu_beds_available: int
    simulated_forecasts: list[ForecastResult]
    simulated_transfers: list[TransferRecommendation]
