"""MediGrid AI API Gateway Entrypoint (Phase 2)."""

from __future__ import annotations

import importlib.util
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from schemas import AvailabilitySource, UserRole
from sqlalchemy.orm import Session

from database.connection import SessionLocal, check_db_health, get_db
from database.seeds.seed_data import seed_database

from .config import get_settings
from .errors import http_exception_handler, validation_exception_handler
from .logging_config import configure_logging
from .security import (
    ActorContext,
    GatewayHardeningMiddleware,
    create_token,
    get_current_actor,
    hash_password,
    require_roles,
    verify_password,
)

settings = get_settings()
logger = configure_logging(settings.LOG_LEVEL)


def _load_service(rel_path: str, module_name: str):
    path = Path(__file__).resolve().parents[3] / rel_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


healthcare_svc = _load_service("services/healthcare-service/service.py", "healthcare_svc")
inventory_svc = _load_service("services/inventory-service/service.py", "inventory_svc")
audit_svc = _load_service("services/audit-service/service.py", "audit_svc")
ai_svc = _load_service("services/ai-service/service.py", "ai_svc")
cmd_svc = _load_service("services/command-center/service.py", "command_center_svc")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API Gateway",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_exception_handler(HTTPException, http_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
app.add_middleware(GatewayHardeningMiddleware, max_per_minute=settings.RATE_LIMIT_PER_MINUTE)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _req_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "req_unknown"))


# --- Request Payloads ---
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=100)


class SessionRequest(BaseModel):
    role: UserRole
    actor_name: str = Field(default="Demo Operator", min_length=2, max_length=60)
    organization_id: str = Field(default="ORG-ALL", min_length=2, max_length=32)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=100)
    role: UserRole
    organization_id: str = Field(default="ORG-METRO", min_length=2, max_length=32)


class UserUpdateRequest(BaseModel):
    role: UserRole
    is_active: bool = True


class HospitalCreateRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    city_zone: str = Field(..., min_length=2, max_length=64)
    organization_id: str = Field(default="ORG-METRO", min_length=2, max_length=32)
    contact_phone: str = Field(default="+91-11-4000-0199", max_length=32)
    icu_beds_total: int = Field(..., ge=0, le=1000)
    icu_beds_available: int = Field(..., ge=0, le=1000)
    er_beds_total: int = Field(..., ge=0, le=1000)
    er_beds_available: int = Field(..., ge=0, le=1000)
    cold_chain_capable: bool = True
    availability_source: AvailabilitySource = AvailabilitySource.VERIFIED


class HospitalUpdateRequest(BaseModel):
    icu_beds_available: int | None = Field(default=None, ge=0, le=1000)
    er_beds_available: int | None = Field(default=None, ge=0, le=1000)
    availability_source: AvailabilitySource | None = None
    cold_chain_capable: bool | None = None


class PatientCreateRequest(BaseModel):
    alias: str = Field(..., min_length=2, max_length=80)
    age_group: str = Field(default="Adult (30-45)", min_length=2, max_length=40)
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"] = "O+"
    assigned_facility_id: str


class PatientUpdateRequest(BaseModel):
    alias: str | None = Field(default=None, min_length=2, max_length=80)
    age_group: str | None = Field(default=None, min_length=2, max_length=40)
    status: Literal["active", "discharged"] | None = None


class AppointmentCreateRequest(BaseModel):
    patient_id: str
    facility_id: str
    department: str = Field(..., min_length=2, max_length=64)
    scheduled_for: str = Field(..., min_length=4, max_length=40)


class AppointmentRescheduleRequest(BaseModel):
    scheduled_for: str = Field(..., min_length=4, max_length=40)


class EmergencyCreateRequest(BaseModel):
    patient_alias: str = Field(..., min_length=2, max_length=80)
    condition: str = Field(..., min_length=3, max_length=120)
    severity: Literal["critical", "high", "moderate"]
    required_item_id: str = Field(..., min_length=2, max_length=40)
    required_units: int = Field(..., ge=1, le=50)


class EmergencyActionRequest(BaseModel):
    escalated_to: str | None = Field(default=None, max_length=80)
    note: str = Field(default="", max_length=240)


class AmbulanceCreateRequest(BaseModel):
    callsign: str = Field(..., min_length=2, max_length=64)
    x: float = Field(default=50.0, ge=0, le=100)
    y: float = Field(default=50.0, ge=0, le=100)


class AmbulanceAssignRequest(BaseModel):
    emergency_id: str
    target_facility_id: str


class AmbulanceTrackRequest(BaseModel):
    trip_status: Literal["dispatched", "en_route", "arrived", "completed"]


class BloodRequestCreate(BaseModel):
    facility_id: str
    blood_group: Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
    units: int = Field(..., ge=1, le=50)
    clinical_note: str = Field(default="Pending medical staff cross-match", max_length=200)


class BloodApproveRequest(BaseModel):
    compatibility_verified_by_human: bool


class MedicineCreateRequest(BaseModel):
    item_id: str = Field(..., min_length=2, max_length=40)
    item_name: str = Field(..., min_length=2, max_length=100)
    category: Literal["medicine", "blood", "oxygen"] = "medicine"
    unit: str = Field(default="vials", max_length=24)
    supplier: str = Field(..., min_length=2, max_length=80)
    storage_requirement: str = Field(default="Room Temp (15-25C)", max_length=64)
    cold_chain_required: bool = False
    unit_cost: float = Field(default=10.0, ge=0)


class BatchCreateRequest(BaseModel):
    batch_id: str = Field(..., min_length=2, max_length=40)
    facility_id: str
    item_id: str
    quantity: int = Field(..., ge=0, le=10000)
    safety_stock: int = Field(default=10, ge=0, le=5000)
    expiry_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    supplier: str = Field(default="Verified Supplier", max_length=80)
    storage_conditions: str = Field(default="Standard", max_length=64)


class StockInRequest(BaseModel):
    batch_id: str
    units: int = Field(..., ge=1, le=10000)
    note: str = Field(default="Restock", max_length=240)


class ConsumeFefoRequest(BaseModel):
    facility_id: str
    item_id: str
    units: int = Field(..., ge=1, le=10000)
    note: str = Field(default="Clinical consumption", max_length=240)
    reference_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class AdjustStockRequest(BaseModel):
    batch_id: str
    new_quantity: int = Field(..., ge=0, le=10000)
    note: str = Field(default="Audit adjustment", max_length=240)


class TransferCreateRequest(BaseModel):
    from_facility_id: str
    to_facility_id: str
    item_id: str
    batch_id: str
    quantity: int = Field(..., ge=1, le=10000)
    note: str = Field(default="", max_length=240)


class TransferDecideRequest(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=240)


class SimulateRequest(BaseModel):
    target_facility_id: str
    demand_surge_multiplier: float = Field(default=2.0, ge=1.0, le=5.0)
    supply_delay_days: int = Field(default=2, ge=0, le=14)
    bed_reduction_pct: int = Field(default=25, ge=0, le=80)
    stock_shortage_pct: int = Field(default=0, ge=0, le=90)
    enable_redistribution: bool = True
    emergency_workload_add: int = Field(default=0, ge=0, le=20)
    scenario_seed: int = Field(default=42, ge=1, le=99999)


class AgentRunRequest(BaseModel):
    query: str = Field(default="", max_length=300)
    selected_agents: list[str] | None = None
    requested_tool: str | None = None


# --- Health ---
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "api-gateway", "version": settings.APP_VERSION}


@app.get("/health/db")
def health_db() -> dict[str, object]:
    if not check_db_health():
        raise HTTPException(status_code=503, detail="Database connectivity check failed.")
    return {"status": "healthy", "database": "connected"}


# --- Auth & Users ---
@app.post("/api/v1/auth/login")
def login(
    req: LoginRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    user = healthcare_svc.get_user_by_username(db, req.username)
    if user is None or not user.is_active or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_token(
        user_id=user.id,
        role=UserRole(user.role),
        actor_name=user.full_name,
        organization_id=user.organization_id,
    )
    audit_svc.record_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        actor_name=user.full_name,
        action="AUTH_LOGIN",
        target_resource=f"user:{user.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
            "organization_id": user.organization_id,
        },
    }


@app.post("/api/v1/auth/logout")
def logout(
    request: Request,
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    healthcare_svc.revoke_token(db, actor.jti)
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="AUTH_LOGOUT",
        target_resource=f"user:{actor.user_id}",
        request_id=_req_id(request),
        result="success",
    )
    return {"status": "logged_out"}


@app.get("/api/v1/auth/me")
def auth_me(actor: Annotated[ActorContext, Depends(get_current_actor)]) -> dict[str, str]:
    return {
        "user_id": actor.user_id,
        "role": actor.role.value,
        "actor_name": actor.actor_name,
        "organization_id": actor.organization_id,
    }


@app.post("/api/v1/auth/session")
def create_demo_session(req: SessionRequest) -> dict[str, object]:
    token = create_token(
        user_id=f"DEMO-{req.role.value.upper()}",
        role=req.role,
        actor_name=req.actor_name,
        organization_id=req.organization_id,
    )
    return {"token": token, "role": req.role.value, "actor_name": req.actor_name}


@app.get("/api/v1/users")
def list_users(
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    users = healthcare_svc.list_users(db, actor.organization_id, actor.role.value)
    return [
        {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name,
            "role": u.role,
            "organization_id": u.organization_id,
            "is_active": u.is_active,
        }
        for u in users
    ]


@app.post("/api/v1/users", status_code=status.HTTP_201_CREATED)
def create_user(
    req: UserCreateRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        user = healthcare_svc.create_user(
            db,
            username=req.username,
            full_name=req.full_name,
            password_hash=hash_password(req.password),
            role=req.role.value,
            organization_id=req.organization_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="USER_CREATED",
        target_resource=f"user:{user.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {"id": user.id, "username": user.username, "role": user.role, "organization_id": user.organization_id}


@app.patch("/api/v1/users/{user_id}")
def update_user(
    user_id: str,
    req: UserUpdateRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    updated = healthcare_svc.update_user_role(db, user_id, req.role.value, req.is_active)
    if updated is None:
        raise HTTPException(status_code=404, detail="User not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="USER_ROLE_UPDATED",
        target_resource=f"user:{user_id}",
        request_id=_req_id(request),
        result="success",
        approval_info=f"role={req.role.value}, active={req.is_active}",
    )
    return {"id": updated.id, "role": updated.role, "is_active": updated.is_active}


# --- Hospitals ---
@app.post("/api/v1/hospitals", status_code=status.HTTP_201_CREATED)
def create_hospital(
    req: HospitalCreateRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    if req.icu_beds_available > req.icu_beds_total or req.er_beds_available > req.er_beds_total:
        raise HTTPException(status_code=422, detail="Available beds cannot exceed total beds.")
    try:
        h = healthcare_svc.create_hospital(db, req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="HOSPITAL_CREATED",
        target_resource=f"hospital:{h.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {
        "id": h.id,
        "name": h.name,
        "city_zone": h.city_zone,
        "organization_id": h.organization_id,
        "icu_beds_available": h.icu_beds_available,
        "icu_beds_total": h.icu_beds_total,
        "availability_source": h.availability_source,
    }


@app.get("/api/v1/hospitals")
def get_hospitals(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
    city_zone: str = "",
    availability_source: str = "",
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": h.id,
            "organization_id": h.organization_id,
            "name": h.name,
            "city_zone": h.city_zone,
            "icu_beds_available": h.icu_beds_available,
            "icu_beds_total": h.icu_beds_total,
            "er_beds_available": h.er_beds_available,
            "er_beds_total": h.er_beds_total,
            "availability_source": h.availability_source,
            "last_updated_at": h.last_updated_at,
        }
        for h in healthcare_svc.list_hospitals(db, city_zone=city_zone, availability_source=availability_source)
    ]


@app.get("/api/v1/hospitals/{hospital_id}")
def get_hospital_by_id(
    hospital_id: str,
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    h = healthcare_svc.get_hospital(db, hospital_id)
    if h is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    return {
        "id": h.id,
        "organization_id": h.organization_id,
        "name": h.name,
        "city_zone": h.city_zone,
        "icu_beds_available": h.icu_beds_available,
        "icu_beds_total": h.icu_beds_total,
        "er_beds_available": h.er_beds_available,
        "er_beds_total": h.er_beds_total,
        "availability_source": h.availability_source,
        "last_updated_at": h.last_updated_at,
    }


@app.patch("/api/v1/hospitals/{hospital_id}")
def update_hospital(
    hospital_id: str,
    req: HospitalUpdateRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        h = healthcare_svc.update_hospital(db, hospital_id, req.model_dump(), actor.organization_id, actor.role.value)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if h is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="HOSPITAL_UPDATED",
        target_resource=f"hospital:{h.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {
        "id": h.id,
        "icu_beds_available": h.icu_beds_available,
        "er_beds_available": h.er_beds_available,
        "availability_source": h.availability_source,
    }


# --- Patients ---
@app.post("/api/v1/patients", status_code=status.HTTP_201_CREATED)
def create_patient(
    req: PatientCreateRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    org = actor.organization_id if actor.organization_id != "ORG-ALL" else "ORG-METRO"
    try:
        pat = healthcare_svc.register_patient(
            db,
            alias=req.alias,
            age_group=req.age_group,
            blood_group=req.blood_group,
            assigned_facility_id=req.assigned_facility_id,
            organization_id=org,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="PATIENT_REGISTERED",
        target_resource=f"patient:{pat.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {"id": pat.id, "alias": pat.alias, "blood_group": pat.blood_group, "organization_id": pat.organization_id}


@app.get("/api/v1/patients")
def list_patients(
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(default="", max_length=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, object]:
    items, total = healthcare_svc.search_patients(
        db, q_text=q, page=page, page_size=page_size, actor_org=actor.organization_id, actor_role=actor.role.value
    )
    return {
        "items": [
            {"id": p.id, "alias": p.alias, "blood_group": p.blood_group, "status": p.status, "organization_id": p.organization_id}
            for p in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/v1/patients/{patient_id}")
def get_patient(
    patient_id: str,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        pat = healthcare_svc.get_patient(db, patient_id, actor.organization_id, actor.role.value)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if pat is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return {"id": pat.id, "alias": pat.alias, "age_group": pat.age_group, "blood_group": pat.blood_group, "status": pat.status}


@app.patch("/api/v1/patients/{patient_id}")
def update_patient(
    patient_id: str,
    req: PatientUpdateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        pat = healthcare_svc.update_patient(db, patient_id, req.model_dump(), actor.organization_id, actor.role.value)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if pat is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return {"id": pat.id, "alias": pat.alias, "status": pat.status}


# --- Appointments ---
@app.post("/api/v1/appointments", status_code=status.HTTP_201_CREATED)
def create_appointment(
    req: AppointmentCreateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    org = actor.organization_id if actor.organization_id != "ORG-ALL" else "ORG-METRO"
    try:
        apt = healthcare_svc.create_appointment(
            db,
            patient_id=req.patient_id,
            facility_id=req.facility_id,
            department=req.department,
            scheduled_for=req.scheduled_for,
            organization_id=org,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"id": apt.id, "status": apt.status, "scheduled_for": apt.scheduled_for}


@app.post("/api/v1/appointments/{appointment_id}/confirm")
def confirm_appointment(
    appointment_id: str,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        apt = healthcare_svc.transition_appointment(
            db, appointment_id=appointment_id, new_status="confirmed", scheduled_for=None, actor_org=actor.organization_id, actor_role=actor.role.value
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if apt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return {"id": apt.id, "status": apt.status}


@app.post("/api/v1/appointments/{appointment_id}/reschedule")
def reschedule_appointment(
    appointment_id: str,
    req: AppointmentRescheduleRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        apt = healthcare_svc.transition_appointment(
            db, appointment_id=appointment_id, new_status="rescheduled", scheduled_for=req.scheduled_for, actor_org=actor.organization_id, actor_role=actor.role.value
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if apt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return {"id": apt.id, "status": apt.status, "scheduled_for": apt.scheduled_for}


@app.post("/api/v1/appointments/{appointment_id}/cancel")
def cancel_appointment(
    appointment_id: str,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        apt = healthcare_svc.transition_appointment(
            db, appointment_id=appointment_id, new_status="cancelled", scheduled_for=None, actor_org=actor.organization_id, actor_role=actor.role.value
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if apt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return {"id": apt.id, "status": apt.status}


# --- Emergencies ---
@app.post("/api/v1/emergencies", status_code=status.HTTP_201_CREATED)
def create_emergency(
    req: EmergencyCreateRequest,
    request: Request,
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    org = actor.organization_id if actor.organization_id != "ORG-ALL" else "ORG-METRO"
    em = healthcare_svc.create_emergency(
        db,
        patient_alias=req.patient_alias,
        condition=req.condition,
        severity=req.severity,
        required_item_id=req.required_item_id,
        required_units=req.required_units,
        organization_id=org,
    )
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="EMERGENCY_CREATED",
        target_resource=f"emergency:{em.id}",
        request_id=_req_id(request),
        result="success",
    )
    return {
        "id": em.id,
        "status": em.status,
        "assigned_facility_id": em.assigned_facility_id,
        "facility_availability_source": em.facility_availability_source,
    }


class EmergencyTransitionRequest(BaseModel):
    target_state: Literal[
        "CREATED",
        "REVIEWED",
        "RESOURCE_CHECKED",
        "AWAITING_APPROVAL",
        "APPROVED",
        "IN_PROGRESS",
        "COMPLETED",
        "REJECTED",
        "CANCELLED",
        "ESCALATED",
    ]
    escalated_to: str | None = Field(default=None, max_length=80)
    note: str = Field(default="", max_length=240)


class ApprovalRequest(BaseModel):
    target_type: Literal["emergency", "ambulance", "medicine_transfer", "blood_transfer"]
    target_id: str
    decision: Literal["approve", "reject"]
    reason: str = Field(..., min_length=3, max_length=240)
    idempotency_key: str = Field(..., min_length=4, max_length=64)


class ReserveFefoRequest(BaseModel):
    facility_id: str
    item_id: str
    units: int = Field(..., ge=1, le=500)


@app.get("/api/v1/emergency/command-center")
def get_command_center(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    return cmd_svc.get_command_center_snapshot(db, ai_svc)


@app.post("/api/v1/emergencies/{emergency_id}/transition")
def transition_emergency(
    emergency_id: str,
    req: EmergencyTransitionRequest,
    request: Request,
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        em = healthcare_svc.transition_emergency_state(
            db,
            emergency_id=emergency_id,
            target_state=req.target_state,
            actor_name=actor.actor_name,
            escalated_to=req.escalated_to,
            note=req.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if em is None:
        raise HTTPException(status_code=404, detail="Emergency not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action=f"EMERGENCY_STATE_{req.target_state}",
        target_resource=f"emergency:{em.id}",
        request_id=_req_id(request),
        result="success",
        approval_info=req.note,
    )
    return {"id": em.id, "status": em.status, "escalated_to": em.escalated_to}


@app.post("/api/v1/inventory/reserve-fefo")
def reserve_fefo(
    req: ReserveFefoRequest,
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    try:
        batches = cmd_svc.reserve_fefo_stock(db, facility_id=req.facility_id, item_id=req.item_id, units=req.units)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"reserved_units": req.units, "batches": batches}


@app.post("/api/v1/approvals")
def submit_approval(
    req: ApprovalRequest,
    request: Request,
    actor: Annotated[
        ActorContext,
        Depends(
            require_roles(
                UserRole.SYSTEM_ADMIN,
                UserRole.HOSPITAL_ADMIN,
                UserRole.DOCTOR,
                UserRole.EMERGENCY_COORDINATOR,
                UserRole.INVENTORY_MANAGER,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    # Enforce role-specific approval authority
    if req.target_type == "blood_transfer" and actor.role not in {UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR}:
        raise HTTPException(status_code=403, detail="Only Doctor, Hospital Admin, or System Admin may approve blood transfers.")
    if req.target_type == "medicine_transfer" and actor.role not in {UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER}:
        raise HTTPException(status_code=403, detail="Only Inventory Manager, Hospital Admin, or System Admin may approve medicine transfers.")

    try:
        rec, replayed = cmd_svc.record_idempotent_approval(
            db,
            target_type=req.target_type,
            target_id=req.target_id,
            decision=req.decision,
            reason=req.reason,
            idempotency_key=req.idempotency_key,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            actor_name=actor.actor_name,
            healthcare_svc=healthcare_svc,
            inventory_svc=inventory_svc,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, inventory_svc.InsufficientStockError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if not replayed:
        audit_svc.record_audit_event(
            db,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            actor_name=actor.actor_name,
            action=f"APPROVAL_{req.target_type.upper()}_{req.decision.upper()}",
            target_resource=f"{req.target_type}:{req.target_id}",
            request_id=_req_id(request),
            result="success",
            approval_info=req.reason,
        )
    return {
        "id": rec.id,
        "target_type": rec.target_type,
        "target_id": rec.target_id,
        "decision": rec.decision,
        "idempotent_replay": replayed,
    }


@app.post("/api/v1/emergencies/{emergency_id}/{action}")
def emergency_workflow(
    emergency_id: str,
    action: Literal["escalate", "approve", "close"],
    req: EmergencyActionRequest,
    request: Request,
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    em = healthcare_svc.update_emergency_workflow(
        db, emergency_id=emergency_id, action=action, escalated_to=req.escalated_to, note=req.note
    )
    if em is None:
        raise HTTPException(status_code=404, detail="Emergency not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action=f"EMERGENCY_{action.upper()}",
        target_resource=f"emergency:{em.id}",
        request_id=_req_id(request),
        result="success",
        approval_info=req.note,
    )
    return {"id": em.id, "status": em.status, "escalated_to": em.escalated_to}


# --- Ambulances ---
@app.post("/api/v1/ambulances", status_code=status.HTTP_201_CREATED)
def register_ambulance(
    req: AmbulanceCreateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.EMERGENCY_COORDINATOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    org = actor.organization_id if actor.organization_id != "ORG-ALL" else "ORG-METRO"
    try:
        amb = healthcare_svc.register_ambulance(db, callsign=req.callsign, organization_id=org, x=req.x, y=req.y)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"id": amb.id, "callsign": amb.callsign, "status": amb.status}


@app.post("/api/v1/ambulances/{ambulance_id}/request-assignment")
def request_ambulance_assignment(
    ambulance_id: str,
    req: AmbulanceAssignRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.EMERGENCY_COORDINATOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    amb = healthcare_svc.ambulance_assignment_step(
        db, ambulance_id=ambulance_id, step="request", emergency_id=req.emergency_id, target_facility_id=req.target_facility_id
    )
    if amb is None:
        raise HTTPException(status_code=404, detail="Ambulance not found.")
    return {"id": amb.id, "status": amb.status, "trip_status": amb.trip_status}


@app.post("/api/v1/ambulances/{ambulance_id}/approve-assignment")
def approve_ambulance_assignment(
    ambulance_id: str,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.EMERGENCY_COORDINATOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    amb = healthcare_svc.ambulance_assignment_step(db, ambulance_id=ambulance_id, step="approve")
    if amb is None:
        raise HTTPException(status_code=404, detail="Ambulance not found.")
    return {"id": amb.id, "status": amb.status, "trip_status": amb.trip_status}


@app.post("/api/v1/ambulances/{ambulance_id}/track")
def track_ambulance(
    ambulance_id: str,
    req: AmbulanceTrackRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.EMERGENCY_COORDINATOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    amb = healthcare_svc.ambulance_assignment_step(db, ambulance_id=ambulance_id, step="track", trip_status=req.trip_status)
    if amb is None:
        raise HTTPException(status_code=404, detail="Ambulance not found.")
    return {"id": amb.id, "status": amb.status, "trip_status": amb.trip_status}


# --- Blood Bank ---
@app.get("/api/v1/blood-bank/inventory")
def get_blood_inventory(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": b.id,
            "facility_id": b.facility_id,
            "blood_group": b.blood_group,
            "units_available": b.units_available,
            "expiry_date": b.expiry_date,
        }
        for b in healthcare_svc.list_blood_inventory(db)
    ]


@app.post("/api/v1/blood-bank/requests", status_code=status.HTTP_201_CREATED)
def create_blood_req(
    req: BloodRequestCreate,
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    org = actor.organization_id if actor.organization_id != "ORG-ALL" else "ORG-METRO"
    try:
        rec = healthcare_svc.create_blood_request(
            db,
            facility_id=req.facility_id,
            blood_group=req.blood_group,
            units=req.units,
            clinical_note=req.clinical_note,
            organization_id=org,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"id": rec.id, "status": rec.status, "compatibility_verified_by_human": rec.compatibility_verified_by_human}


@app.post("/api/v1/blood-bank/requests/{request_id}/approve")
def approve_blood_req(
    request_id: str,
    req: BloodApproveRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        rec = healthcare_svc.approve_blood_request(
            db,
            request_id=request_id,
            approved_by=actor.actor_name,
            compatibility_verified=req.compatibility_verified_by_human,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if rec is None:
        raise HTTPException(status_code=404, detail="Blood request not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="BLOOD_REQUEST_APPROVED",
        target_resource=f"blood_request:{rec.id}",
        request_id=_req_id(request),
        result="success",
        approval_info="Human compatibility verified",
    )
    return {"id": rec.id, "status": rec.status, "compatibility_verified_by_human": rec.compatibility_verified_by_human}


# --- Inventory Intelligence & FEFO ---
@app.get("/api/v1/medicines")
def list_medicines(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {"item_id": m.item_id, "item_name": m.item_name, "category": m.category, "cold_chain_required": m.cold_chain_required}
        for m in inventory_svc.list_medicines(db)
    ]


@app.post("/api/v1/medicines", status_code=status.HTTP_201_CREATED)
def create_medicine(
    req: MedicineCreateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    try:
        m = inventory_svc.create_medicine(db, req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"item_id": m.item_id, "item_name": m.item_name}


@app.get("/api/v1/inventory/batches")
def get_inventory_batches(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
    facility_id: str = "",
    item_id: str = "",
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "batch_id": b.batch_id,
            "facility_id": b.facility_id,
            "item_id": b.item_id,
            "quantity": b.quantity,
            "expiry_date": b.expiry_date,
            "supplier": b.supplier,
        }
        for b in inventory_svc.list_batches_fefo(db, facility_id=facility_id, item_id=item_id)
    ]


@app.post("/api/v1/inventory/batches", status_code=status.HTTP_201_CREATED)
def create_batch(
    req: BatchCreateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        b = inventory_svc.add_batch(db, req.model_dump(), actor.user_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"batch_id": b.batch_id, "quantity": b.quantity, "expiry_date": b.expiry_date}


@app.post("/api/v1/inventory/stock-in")
def stock_in(
    req: StockInRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        b = inventory_svc.stock_in(db, batch_id=req.batch_id, units=req.units, actor_id=actor.user_id, note=req.note)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"batch_id": b.batch_id, "quantity": b.quantity}


@app.post("/api/v1/inventory/consume-fefo")
def consume_fefo(
    req: ConsumeFefoRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        allocations = inventory_svc.consume_fefo(
            db,
            facility_id=req.facility_id,
            item_id=req.item_id,
            units=req.units,
            actor_id=actor.user_id,
            note=req.note,
            reference_date=req.reference_date,
        )
    except inventory_svc.InsufficientStockError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"consumed_units": req.units, "allocations": allocations}


@app.post("/api/v1/inventory/adjust")
def adjust_stock(
    req: AdjustStockRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        b = inventory_svc.adjust_stock(db, batch_id=req.batch_id, new_quantity=req.new_quantity, actor_id=actor.user_id, note=req.note)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="INVENTORY_ADJUSTED",
        target_resource=f"batch:{b.batch_id}",
        request_id=_req_id(request),
        result="success",
        approval_info=req.note,
    )
    return {"batch_id": b.batch_id, "quantity": b.quantity}


@app.post("/api/v1/inventory/transfers", status_code=status.HTTP_201_CREATED)
def create_transfer(
    req: TransferCreateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        trf = inventory_svc.create_transfer_request(
            db,
            from_facility_id=req.from_facility_id,
            to_facility_id=req.to_facility_id,
            item_id=req.item_id,
            batch_id=req.batch_id,
            quantity=req.quantity,
            requested_by=actor.user_id,
            note=req.note,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, inventory_svc.InsufficientStockError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"id": trf.id, "status": trf.status, "quantity": trf.quantity}


@app.post("/api/v1/inventory/transfers/{transfer_id}/decide")
def decide_transfer(
    transfer_id: str,
    req: TransferDecideRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        trf = inventory_svc.decide_transfer_request(
            db, transfer_id=transfer_id, decision=req.decision, approved_by=actor.user_id, note=req.note
        )
    except (ValueError, inventory_svc.InsufficientStockError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if trf is None:
        raise HTTPException(status_code=404, detail="Transfer request not found.")
    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action=f"TRANSFER_{req.decision.upper()}",
        target_resource=f"transfer:{trf.id}",
        request_id=_req_id(request),
        result="success",
        approval_info=req.note,
    )
    return {"id": trf.id, "status": trf.status}


@app.get("/api/v1/inventory/movements")
def get_movements(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
    facility_id: str = "",
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": m.id,
            "facility_id": m.facility_id,
            "batch_id": m.batch_id,
            "movement_type": m.movement_type,
            "quantity_delta": m.quantity_delta,
            "created_at": m.created_at,
        }
        for m in inventory_svc.list_movements(db, facility_id=facility_id)
    ]


@app.get("/api/v1/audit-logs")
def get_audit_logs(
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": a.id,
            "timestamp": a.timestamp,
            "actor_id": a.actor_id,
            "actor_role": a.actor_role,
            "action": a.action,
            "target_resource": a.target_resource,
            "request_id": a.request_id,
            "result": a.result,
        }
        for a in audit_svc.list_audit_events(db)
    ]


@app.get("/api/v1/appointments")
def get_appointments(
    actor: Annotated[
        ActorContext,
        Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR, UserRole.EMERGENCY_COORDINATOR)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    return [
        {
            "id": a.id,
            "patient_id": a.patient_id,
            "facility_id": a.facility_id,
            "department": a.department,
            "scheduled_for": a.scheduled_for,
            "status": a.status,
        }
        for a in healthcare_svc.list_appointments(db, actor.organization_id, actor.role.value)
    ]


@app.get("/api/v1/emergencies")
def get_emergencies(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": e.id,
            "patient_alias": e.patient_alias,
            "condition": e.condition,
            "severity": e.severity,
            "required_item_id": e.required_item_id,
            "required_units": e.required_units,
            "assigned_facility_id": e.assigned_facility_id,
            "facility_availability_source": e.facility_availability_source,
            "ambulance_id": e.ambulance_id,
            "status": e.status,
            "escalated_to": e.escalated_to,
            "created_at": e.created_at,
        }
        for e in healthcare_svc.list_emergencies(db)
    ]


@app.get("/api/v1/ambulances")
def get_ambulances(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": a.id,
            "callsign": a.callsign,
            "status": a.status,
            "assigned_emergency_id": a.assigned_emergency_id,
            "target_facility_id": a.target_facility_id,
            "trip_status": a.trip_status,
        }
        for a in healthcare_svc.list_ambulances(db)
    ]


@app.get("/api/v1/inventory/transfers")
def get_transfers(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": t.id,
            "from_facility_id": t.from_facility_id,
            "to_facility_id": t.to_facility_id,
            "item_id": t.item_id,
            "batch_id": t.batch_id,
            "quantity": t.quantity,
            "status": t.status,
            "created_at": t.created_at,
        }
        for t in inventory_svc.list_transfers(db)
    ]


@app.get("/api/v1/ai/status")
def get_ai_status(actor: Annotated[ActorContext, Depends(get_current_actor)]) -> dict[str, str]:
    _ = actor
    return ai_svc.get_ai_readiness()


@app.get("/api/v1/ai/health")
def get_ai_health(actor: Annotated[ActorContext, Depends(get_current_actor)]) -> dict[str, object]:
    _ = actor
    return ai_svc.get_ai_readiness()


@app.get("/api/v1/ai/forecasts")
def get_ai_forecasts(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
    horizon_days: int = Query(default=7, ge=1, le=30),
) -> list[dict[str, object]]:
    _ = actor
    return ai_svc.run_forecasts(db, horizon_days=horizon_days, persist=False)


@app.post("/api/v1/ai/forecasts/generate")
def generate_ai_forecasts(
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
    horizon_days: int = Query(default=7, ge=1, le=30),
) -> list[dict[str, object]]:
    _ = actor
    return ai_svc.run_forecasts(db, horizon_days=horizon_days, persist=True)


@app.get("/api/v1/ai/forecasts/history")
def get_ai_forecast_history(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": p.id,
            "facility_id": p.facility_id,
            "item_id": p.item_id,
            "horizon_days": p.horizon_days,
            "predicted_daily_burn": p.predicted_daily_burn,
            "days_remaining": p.days_remaining,
            "model_used": p.model_used,
            "model_version": p.model_version,
            "holdout_mae": p.holdout_mae,
            "generated_at": p.generated_at,
        }
        for p in ai_svc.list_forecast_history(db)
    ]


@app.get("/api/v1/ai/models/evaluate")
def get_ai_model_evaluation(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    return ai_svc.evaluate_models(db)


@app.post("/api/v1/ai/anomalies/detect")
def run_anomaly_detection(
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return ai_svc.detect_and_store_anomalies(db, persist=True)


@app.get("/api/v1/ai/anomalies")
def get_anomalies(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": a.id,
            "facility_id": a.facility_id,
            "item_id": a.item_id,
            "anomaly_score": a.anomaly_score,
            "explanation": a.explanation,
            "investigation_status": a.investigation_status,
            "investigation_note": a.investigation_note,
            "detected_at": a.detected_at,
        }
        for a in ai_svc.list_anomalies(db)
    ]


class AnomalyInvestigateRequest(BaseModel):
    investigation_status: Literal["open", "investigating", "false_positive", "resolved"]
    note: str = Field(default="", max_length=240)


@app.patch("/api/v1/ai/anomalies/{anomaly_id}/investigate")
def investigate_anomaly(
    anomaly_id: str,
    req: AnomalyInvestigateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    rec = ai_svc.investigate_anomaly(db, anomaly_id=anomaly_id, status=req.investigation_status, note=req.note)
    if rec is None:
        raise HTTPException(status_code=404, detail="Anomaly record not found.")
    return {"id": rec.id, "investigation_status": rec.investigation_status, "investigation_note": rec.investigation_note}


@app.post("/api/v1/ai/optimizations/run")
def run_ai_optimizations(
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.INVENTORY_MANAGER, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _ = actor
    return ai_svc.run_optimizations(db, persist=True)


@app.get("/api/v1/ai/optimizations")
def get_ai_optimizations(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    res = ai_svc.run_optimizations(db, persist=False)
    return list(res.get("recommendations", []))  # type: ignore[arg-type]


@app.post("/api/v1/ai/agents/run")
async def run_agents_endpoint(
    req: AgentRunRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    import importlib

    orch_mod = importlib.import_module("ai.agents.orchestrator")
    try:
        res = await ai_svc.run_multi_agent_orchestrator(
            db,
            actor_id=actor.user_id,
            role=actor.role.value,
            query=req.query,
            selected_agents=req.selected_agents,
            requested_tool=req.requested_tool,
            gemini_api_key=settings.GEMINI_API_KEY,
            gemini_model=settings.GEMINI_MODEL,
        )
    except orch_mod.PromptInjectionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except orch_mod.UnauthorizedAgentToolError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    audit_svc.record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        actor_name=actor.actor_name,
        action="AI_AGENTS_RUN",
        target_resource=f"trace:{res['trace_id']}",
        request_id=_req_id(request),
        result="success",
    )
    return res


@app.get("/api/v1/ai/agents/history")
def get_agents_history(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "trace_id": a.trace_id,
            "actor_role": a.actor_role,
            "query_summary": a.query_summary,
            "agents_executed": a.agents_executed,
            "synthesis_mode": a.synthesis_mode,
            "status": a.status,
            "duration_ms": a.duration_ms,
            "created_at": a.created_at,
        }
        for a in ai_svc.list_agent_history(db)
    ]


@app.get("/api/v1/ai/simulations/history")
def get_simulations_history(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": s.id,
            "target_facility_id": s.target_facility_id,
            "baseline_critical": s.baseline_critical,
            "simulated_critical": s.simulated_critical,
            "scenario_seed": s.scenario_seed,
            "created_at": s.created_at,
        }
        for s in ai_svc.list_simulation_history(db)
    ]


@app.post("/api/v1/ai/simulate")
def run_ai_simulation(
    req: SimulateRequest,
    actor: Annotated[ActorContext, Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.ANALYST))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    try:
        return ai_svc.run_simulation(
            db,
            actor_id=actor.user_id,
            target_facility_id=req.target_facility_id,
            demand_surge_multiplier=req.demand_surge_multiplier,
            supply_delay_days=req.supply_delay_days,
            bed_reduction_pct=req.bed_reduction_pct,
            stock_shortage_pct=req.stock_shortage_pct,
            enable_redistribution=req.enable_redistribution,
            emergency_workload_add=req.emergency_workload_add,
            scenario_seed=req.scenario_seed,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
