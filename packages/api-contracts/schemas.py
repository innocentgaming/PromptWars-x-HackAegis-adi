"""Canonical Pydantic v2 API contracts and standard error schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class UserRole(StrEnum):
    SYSTEM_ADMIN = "system_admin"
    HOSPITAL_ADMIN = "hospital_admin"
    DOCTOR = "doctor"
    EMERGENCY_COORDINATOR = "emergency_coordinator"
    INVENTORY_MANAGER = "inventory_manager"
    ANALYST = "analyst"


class AvailabilitySource(StrEnum):
    VERIFIED = "verified"
    REPORTED = "reported"
    UNKNOWN = "unknown"


class RiskLevel(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    STABLE = "stable"


class ApiErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    timestamp: str


class ApiErrorResponse(BaseModel):
    error: ApiErrorDetail


class HospitalSchema(BaseModel):
    id: str
    name: str = Field(..., min_length=3, max_length=80)
    city_zone: str = Field(..., min_length=2, max_length=50)
    contact_phone: str = "+91-11-4000-0100"
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    icu_beds_total: int = Field(..., ge=0)
    icu_beds_available: int = Field(..., ge=0)
    er_beds_total: int = Field(..., ge=0)
    er_beds_available: int = Field(..., ge=0)
    cold_chain_capable: bool = True
    availability_source: AvailabilitySource = AvailabilitySource.VERIFIED
    last_updated_at: str


class PatientSchema(BaseModel):
    id: str
    alias: str = Field(..., min_length=2, max_length=60)
    age_group: str = Field(..., min_length=2, max_length=30)
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    assigned_facility_id: str
    status: Literal["active", "discharged"] = "active"


class EmergencyRequestSchema(BaseModel):
    id: str
    patient_alias: str = Field(..., min_length=2, max_length=60)
    condition: str = Field(..., min_length=3, max_length=120)
    severity: Literal["critical", "high", "moderate"]
    required_item_id: str
    required_units: int = Field(..., ge=1, le=50)
    assigned_facility_id: str
    facility_availability_source: AvailabilitySource
    ambulance_id: str
    eta_minutes: int = Field(..., ge=0)
    status: Literal["dispatched", "en_route", "arrived", "resolved", "escalated"]


class AmbulanceSchema(BaseModel):
    id: str
    callsign: str
    status: Literal["idle", "en_route", "on_scene"]
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    assigned_emergency_id: str | None = None
    target_facility_id: str | None = None
    eta_minutes: int = Field(default=0, ge=0)
    location_source: str = "Simulated GPS Telemetry"


class MedicineSchema(BaseModel):
    item_id: str
    item_name: str
    category: Literal["medicine", "blood", "oxygen"]
    cold_chain_required: bool = False
    unit_cost: float = Field(..., ge=0)


class InventoryBatchSchema(BaseModel):
    batch_id: str
    facility_id: str
    item_id: str
    supplier: str
    quantity: int = Field(..., ge=0)
    safety_stock: int = Field(..., ge=0)
    expiry_days: int = Field(..., ge=0)


class ForecastSchema(BaseModel):
    facility_id: str
    item_id: str
    predicted_daily_burn: float = Field(..., gt=0)
    days_remaining: float = Field(..., ge=0)
    ci_90_low: float
    ci_90_high: float
    risk_level: RiskLevel
    holdout_mae: float = Field(..., ge=0)
    baseline_mae: float = Field(..., ge=0)
    holdout_wape: float = Field(..., ge=0)
    is_anomaly: bool
    model_used: str
    model_version: str
    generated_at: str


class OptimizationRecommendationSchema(BaseModel):
    id: str
    from_facility_id: str
    to_facility_id: str
    item_id: str
    batch_id: str
    quantity: int = Field(..., ge=1)
    cold_chain_verified: bool
    fefo_expiry_days: int = Field(..., gt=7)
    assumptions: str
    status: Literal["recommended", "approved", "rejected", "escalated"]


class ApprovalSchema(BaseModel):
    target_id: str
    decision: Literal["approve", "reject", "escalate"]
    note: str = Field(default="", max_length=240)
    approved_by_role: UserRole
    compatibility_verified_by_human: bool = False


class AuditEventSchema(BaseModel):
    id: str
    timestamp: str
    actor_role: str
    actor_name: str
    action: str
    detail: str
