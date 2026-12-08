"""Strict Pydantic v2 domain models for AegisMed AI."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class UserRole(str, Enum):
    PATIENT = "patient"
    AMBULANCE = "ambulance"
    HOSPITAL = "hospital"
    DOCTOR = "doctor"
    ADMIN = "admin"


class RiskLevel(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    STABLE = "stable"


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
    quantity: int = Field(..., ge=0)
    safety_stock: int = Field(..., ge=0)
    daily_burn_base: float = Field(..., gt=0)
    expiry_days: int = Field(..., ge=0)
    cold_chain_required: bool = False
    unit_cost: float = Field(..., ge=0)
    history_30d: list[float] = Field(default_factory=list)


class Facility(BaseModel):
    id: str
    name: str
    city_zone: str
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    icu_beds_total: int = Field(..., ge=0)
    icu_beds_available: int = Field(..., ge=0)
    er_beds_total: int = Field(..., ge=0)
    er_beds_available: int = Field(..., ge=0)
    cold_chain_capable: bool = True
    surge_multiplier: float = Field(default=1.0, ge=1.0, le=5.0)


class AmbulanceUnit(BaseModel):
    id: str
    callsign: str
    status: Literal["idle", "en_route", "on_scene"]
    x: float = Field(..., ge=0, le=100)
    y: float = Field(..., ge=0, le=100)
    assigned_emergency_id: str | None = None
    target_facility_id: str | None = None
    eta_minutes: int = Field(default=0, ge=0)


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
    holdout_mae: float
    holdout_wape: float
    model_used: str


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
    status: TransferStatus


class TransferDecision(BaseModel):
    decision: Literal["approve", "reject", "escalate"]
    note: str = Field(default="", max_length=240)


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


class AuditEntry(BaseModel):
    id: str
    timestamp: str
    actor_role: str
    actor_name: str
    action: str
    detail: str


class SimulationStepResponse(BaseModel):
    step: int
    title: str
    description: str
    events_triggered: list[str]
