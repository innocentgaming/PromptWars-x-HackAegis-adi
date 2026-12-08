"""MediGrid AI FastAPI Application (PRD v1.0)."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .engines.orchestrator import generate_orchestrator_brief
from .models import (
    AppointmentCreate,
    AppointmentRecord,
    BatchConsume,
    BatchCreate,
    BloodRequestCreate,
    BloodRequestRecord,
    EmergencyCase,
    EmergencyRequestCreate,
    Facility,
    FacilityCapacityUpdate,
    FacilityCreate,
    ForecastResult,
    LoginRequest,
    MedicineBatch,
    OrchestratorBrief,
    OrchestratorRequest,
    PatientCreate,
    PatientRecord,
    SessionRequest,
    SessionResponse,
    TransferDecision,
    TransferRecommendation,
    UserRole,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from .security import (
    DEMO_USERS,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    create_token,
    get_current_actor,
    require_roles,
    verify_password,
)
from .store import store

app = FastAPI(
    title="MediGrid AI — Intelligent Healthcare Operations & Emergency Response",
    version="1.0.0",
    description="Unified healthcare coordination (MediLink CARE) and AI supply-chain intelligence (MediStock AI).",
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_per_minute=settings.rate_limit_per_minute)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness & readiness check."""
    return {"status": "healthy", "service": "medigrid-ai", "mode": "synthetic-demo"}


@app.post("/api/auth/login", response_model=SessionResponse)
def login(req: LoginRequest) -> SessionResponse:
    """Authenticate with username and PBKDF2-verified password."""
    record = DEMO_USERS.get(req.username.strip().lower())
    if record is None or not verify_password(req.password, record[2]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    role, actor_name, _ = record
    ttl = 3600
    return SessionResponse(
        token=create_token(role, actor_name, ttl_seconds=ttl),
        role=role,
        actor_name=actor_name,
        expires_in_seconds=ttl,
    )


@app.post("/api/auth/session", response_model=SessionResponse)
def create_demo_session(req: SessionRequest) -> SessionResponse:
    """Issue a signed HMAC session token for synthetic demo role switching."""
    ttl = 3600
    token = create_token(req.role, req.actor_name, ttl_seconds=ttl)
    return SessionResponse(
        token=token,
        role=req.role,
        actor_name=req.actor_name,
        expires_in_seconds=ttl,
    )


@app.get("/api/network/overview")
def network_overview(
    actor: tuple[UserRole, str] = Depends(get_current_actor),
) -> dict[str, object]:
    """Return unified dashboard state calculated from live application records."""
    _ = actor
    forecasts, transfers = store.refresh_intelligence()
    # Sort batches by FEFO (earliest expiry first)
    fefo_batches = sorted(store.batches, key=lambda b: b.expiry_days)
    return {
        "facilities": list(store.facilities.values()),
        "batches": fefo_batches,
        "ambulances": store.ambulances,
        "emergencies": store.emergencies,
        "patients": store.patients,
        "appointments": store.appointments,
        "blood_requests": store.blood_requests,
        "forecasts": forecasts,
        "transfers": transfers,
        "audit_log": store.audit_log[:30],
    }


# --- Module 3: Hospital Network ---
@app.post("/api/hospitals", response_model=Facility, status_code=status.HTTP_201_CREATED)
def register_hospital(
    req: FacilityCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN)
    ),
) -> Facility:
    role, name = actor
    return store.create_facility(req, role.value, name)


@app.patch("/api/hospitals/{facility_id}/capacity", response_model=Facility)
def update_hospital_capacity(
    facility_id: str,
    req: FacilityCapacityUpdate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN)
    ),
) -> Facility:
    role, name = actor
    updated = store.update_facility_capacity(facility_id, req, role.value, name)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found.")
    return updated


# --- Module 4: Patient & Appointment Management ---
@app.get("/api/patients", response_model=list[PatientRecord])
def list_patients(
    q: str = Query(default="", max_length=60),
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.SYSTEM_ADMIN,
            UserRole.HOSPITAL_ADMIN,
            UserRole.DOCTOR,
            UserRole.EMERGENCY_COORDINATOR,
        )
    ),
) -> list[PatientRecord]:
    _ = actor
    term = q.strip().lower()
    if not term:
        return store.patients
    return [p for p in store.patients if term in p.alias.lower() or term in p.id.lower()]


@app.post("/api/patients", response_model=PatientRecord, status_code=status.HTTP_201_CREATED)
def create_patient(
    req: PatientCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR)
    ),
) -> PatientRecord:
    role, name = actor
    pat = store.create_patient(req, role.value, name)
    if pat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned hospital not found.")
    return pat


@app.post("/api/appointments", response_model=AppointmentRecord, status_code=status.HTTP_201_CREATED)
def create_appointment(
    req: AppointmentCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR)
    ),
) -> AppointmentRecord:
    role, name = actor
    apt = store.create_appointment(req, role.value, name)
    if apt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient or hospital not found.")
    return apt


@app.post("/api/appointments/{appointment_id}/cancel", response_model=AppointmentRecord)
def cancel_appointment(
    appointment_id: str,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.SYSTEM_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DOCTOR)
    ),
) -> AppointmentRecord:
    role, name = actor
    apt = store.cancel_appointment(appointment_id, role.value, name)
    if apt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    return apt


# --- Module 5 & 6: Emergency & Ambulance Coordination ---
@app.post("/api/emergencies", response_model=EmergencyCase, status_code=status.HTTP_201_CREATED)
def create_emergency(
    req: EmergencyRequestCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.EMERGENCY_COORDINATOR,
            UserRole.DOCTOR,
            UserRole.HOSPITAL_ADMIN,
            UserRole.SYSTEM_ADMIN,
        )
    ),
) -> EmergencyCase:
    role, name = actor
    return store.create_emergency(req, role.value, name)


@app.post("/api/emergencies/{emergency_id}/close", response_model=EmergencyCase)
def close_emergency(
    emergency_id: str,
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.EMERGENCY_COORDINATOR,
            UserRole.DOCTOR,
            UserRole.HOSPITAL_ADMIN,
            UserRole.SYSTEM_ADMIN,
        )
    ),
) -> EmergencyCase:
    role, name = actor
    closed = store.close_emergency(emergency_id, role.value, name)
    if closed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found.")
    return closed


# --- Module 7: Blood Bank Management ---
@app.post("/api/blood-bank/requests", response_model=BloodRequestRecord, status_code=status.HTTP_201_CREATED)
def create_blood_request(
    req: BloodRequestCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.DOCTOR,
            UserRole.EMERGENCY_COORDINATOR,
            UserRole.HOSPITAL_ADMIN,
            UserRole.SYSTEM_ADMIN,
        )
    ),
) -> BloodRequestRecord:
    role, name = actor
    rec = store.create_blood_request(req, role.value, name)
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found.")
    return rec


@app.post("/api/blood-bank/requests/{request_id}/approve", response_model=BloodRequestRecord)
def approve_blood_request(
    request_id: str,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.DOCTOR, UserRole.HOSPITAL_ADMIN, UserRole.SYSTEM_ADMIN)
    ),
) -> BloodRequestRecord:
    role, name = actor
    rec = store.approve_blood_request(request_id, role.value, name)
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blood request not found.")
    return rec


# --- Module 8: Medicine Inventory & FEFO ---
@app.post("/api/inventory/batches", response_model=MedicineBatch, status_code=status.HTTP_201_CREATED)
def add_inventory_batch(
    req: BatchCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN, UserRole.SYSTEM_ADMIN)
    ),
) -> MedicineBatch:
    role, name = actor
    batch = store.add_batch(req, role.value, name)
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found.")
    return batch


@app.post("/api/inventory/consume", response_model=MedicineBatch)
def consume_inventory_batch(
    req: BatchConsume,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.INVENTORY_MANAGER, UserRole.HOSPITAL_ADMIN, UserRole.SYSTEM_ADMIN)
    ),
) -> MedicineBatch:
    role, name = actor
    batch = store.consume_batch(req, role.value, name)
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")
    return batch


# --- Module 9, 10, 11: AI Forecasting, Anomaly Detection & MILP Optimization ---
@app.get("/api/forecasts", response_model=list[ForecastResult])
def list_forecasts(
    actor: tuple[UserRole, str] = Depends(get_current_actor),
) -> list[ForecastResult]:
    _ = actor
    return store.get_forecasts()


@app.post("/api/optimizer/run", response_model=list[TransferRecommendation])
def run_optimizer(
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.INVENTORY_MANAGER,
            UserRole.HOSPITAL_ADMIN,
            UserRole.SYSTEM_ADMIN,
            UserRole.ANALYST,
        )
    ),
) -> list[TransferRecommendation]:
    _ = actor
    _, transfers = store.refresh_intelligence()
    return transfers


@app.post("/api/transfers/{transfer_id}/decide", response_model=TransferRecommendation)
def decide_transfer(
    transfer_id: str,
    body: TransferDecision,
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.INVENTORY_MANAGER,
            UserRole.HOSPITAL_ADMIN,
            UserRole.DOCTOR,
            UserRole.SYSTEM_ADMIN,
        )
    ),
) -> TransferRecommendation:
    role, name = actor
    updated = store.decide_transfer(transfer_id, body.decision, body.note, role.value, name)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")
    return updated


# --- Module 12: Multi-Agent AI Assistant ---
@app.post("/api/orchestrator/brief", response_model=OrchestratorBrief)
async def orchestrator_brief(
    req: OrchestratorRequest,
    actor: tuple[UserRole, str] = Depends(get_current_actor),
) -> OrchestratorBrief:
    _ = actor
    forecasts, transfers = store.refresh_intelligence()
    return await generate_orchestrator_brief(
        facilities=store.facilities,
        forecasts=forecasts,
        emergencies=store.emergencies,
        transfers=transfers,
        focus_facility_id=req.focus_facility_id,
        question=req.question,
    )


# --- Module 13: Non-Mutating Digital Twin What-If Simulation ---
@app.post("/api/simulations/what-if", response_model=WhatIfSimulationResponse)
def run_what_if(
    req: WhatIfSimulationRequest,
    actor: tuple[UserRole, str] = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.HOSPITAL_ADMIN,
            UserRole.SYSTEM_ADMIN,
        )
    ),
) -> WhatIfSimulationResponse:
    role, name = actor
    res = store.run_what_if_simulation(req, role.value, name)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target hospital not found.")
    return res


# --- Module 14: Authorized Analytics Export ---
@app.get("/api/reports/export")
def export_report(
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.ANALYST, UserRole.HOSPITAL_ADMIN, UserRole.SYSTEM_ADMIN)
    ),
) -> dict[str, object]:
    role, name = actor
    forecasts, transfers = store.refresh_intelligence()
    return {
        "report_title": "MediGrid AI Operational & Supply Intelligence Report",
        "exported_by": f"{name} ({role.value})",
        "hospitals_count": len(store.facilities),
        "active_patients_count": len(store.patients),
        "emergencies_count": len(store.emergencies),
        "critical_stock_alerts": len([f for f in forecasts if f.risk_level.value == "critical"]),
        "milp_transfers_count": len(transfers),
        "forecasts": forecasts,
        "transfers": transfers,
    }


@app.post("/api/demo/reset")
def demo_reset(
    actor: tuple[UserRole, str] = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
) -> dict[str, str]:
    _ = actor
    store.reset_demo()
    return {"status": "reset"}
