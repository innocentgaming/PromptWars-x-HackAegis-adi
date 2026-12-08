"""Canonical Pydantic v2 API contracts for MediGrid AI (Phase 2)."""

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


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class UserSchema(BaseModel):
    id: str
    username: str
    full_name: str
    role: UserRole
    organization_id: str
    is_active: bool
    created_at: str


class HospitalSchema(BaseModel):
    id: str
    organization_id: str
    name: str
    city_zone: str
    contact_phone: str
    x: float
    y: float
    icu_beds_total: int
    icu_beds_available: int
    er_beds_total: int
    er_beds_available: int
    cold_chain_capable: bool
    availability_source: AvailabilitySource
    last_updated_at: str


class PatientSchema(BaseModel):
    id: str
    organization_id: str
    alias: str
    age_group: str
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    assigned_facility_id: str
    status: Literal["active", "discharged"]
    created_at: str
    updated_at: str


class AppointmentSchema(BaseModel):
    id: str
    organization_id: str
    patient_id: str
    facility_id: str
    department: str
    scheduled_for: str
    status: Literal["scheduled", "confirmed", "rescheduled", "cancelled", "completed"]
    created_at: str
    updated_at: str


class EmergencyRequestSchema(BaseModel):
    id: str
    organization_id: str
    patient_alias: str
    condition: str
    severity: Literal["critical", "high", "moderate"]
    required_item_id: str
    required_units: int
    assigned_facility_id: str | None
    facility_availability_source: AvailabilitySource
    ambulance_id: str | None
    status: Literal["requested", "escalated", "approved", "en_route", "closed"]
    escalated_to: str | None = None
    created_at: str
    updated_at: str


class AmbulanceSchema(BaseModel):
    id: str
    organization_id: str
    callsign: str
    status: Literal["idle", "assignment_requested", "en_route", "on_scene"]
    x: float
    y: float
    assigned_emergency_id: str | None
    target_facility_id: str | None
    trip_status: str


class BloodInventorySchema(BaseModel):
    id: str
    facility_id: str
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    units_available: int
    expiry_date: str
    updated_at: str


class MedicineSchema(BaseModel):
    item_id: str
    item_name: str
    category: Literal["medicine", "blood", "oxygen"]
    unit: str
    supplier: str
    storage_requirement: str
    cold_chain_required: bool
    unit_cost: float


class InventoryBatchSchema(BaseModel):
    batch_id: str
    facility_id: str
    item_id: str
    quantity: int
    safety_stock: int
    expiry_date: str
    supplier: str
    storage_conditions: str


class StockMovementSchema(BaseModel):
    id: str
    facility_id: str
    item_id: str
    batch_id: str
    movement_type: Literal["stock_in", "stock_out", "adjustment", "transfer_in", "transfer_out"]
    quantity_delta: int
    actor_id: str
    note: str
    created_at: str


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
    model_used: str
    model_version: str
    generated_at: str


class AnomalySchema(BaseModel):
    facility_id: str
    item_id: str
    is_anomaly: bool
    anomaly_score: float
    signal_note: str
    detected_at: str


class OptimizationRecommendationSchema(BaseModel):
    id: str
    from_facility_id: str
    to_facility_id: str
    item_id: str
    batch_id: str
    quantity: int = Field(..., ge=1)
    cold_chain_verified: bool
    assumptions: str
    status: Literal["recommended", "approved", "rejected", "escalated"]


class TransferApprovalSchema(BaseModel):
    id: str
    from_facility_id: str
    to_facility_id: str
    item_id: str
    batch_id: str
    quantity: int
    status: Literal["pending", "approved", "rejected"]
    requested_by: str
    approved_by: str | None
    note: str
    created_at: str
    updated_at: str


class AuditEventSchema(BaseModel):
    id: str
    timestamp: str
    actor_id: str
    actor_role: str
    actor_name: str
    action: str
    target_resource: str
    request_id: str
    result: str
    approval_info: str = ""


class EmergencyLifecycleStatus(StrEnum):
    CREATED = "CREATED"
    REVIEWED = "REVIEWED"
    RESOURCE_CHECKED = "RESOURCE_CHECKED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    ESCALATED = "ESCALATED"


class FreshnessStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    REPORTED = "REPORTED"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"


class RequestedResourceSchema(BaseModel):
    item_id: str
    units: int = Field(..., ge=1, le=500)
    cold_chain_required: bool = False


class MedicineAvailabilitySchema(BaseModel):
    facility_id: str
    item_id: str
    valid_stock: int
    reserved_units: int
    usable_stock: int
    shortage_status: Literal["current_shortage", "predicted_shortage", "adequate", "unknown"]
    freshness: FreshnessStatus


class HospitalReadinessSchema(BaseModel):
    hospital_id: str
    hospital_name: str
    city_zone: str
    icu_beds_available: int
    icu_beds_total: int
    er_beds_available: int
    er_beds_total: int
    usable_stock_for_request: int
    freshness: FreshnessStatus
    data_source: str
    last_updated_at: str


class ForecastSummarySchema(BaseModel):
    facility_id: str
    item_id: str
    horizon_days: int
    predicted_daily_burn: float
    days_remaining: float
    risk_level: RiskLevel
    model_version: str
    shortage_type: Literal["current_shortage", "predicted_shortage", "unknown", "none"]
    generated_at: str


class ResourceRecommendationSchema(BaseModel):
    id: str
    from_facility_id: str
    to_facility_id: str
    item_id: str
    batch_id: str
    quantity: int
    constraints_respected: list[str]
    requires_human_approval: bool = True


class ApprovalRecordSchema(BaseModel):
    id: str
    target_type: Literal["emergency", "ambulance", "medicine_transfer", "blood_transfer"]
    target_id: str
    decision: Literal["approve", "reject"]
    reason: str
    idempotency_key: str
    actor_id: str
    actor_role: UserRole
    actor_name: str
    created_at: str
