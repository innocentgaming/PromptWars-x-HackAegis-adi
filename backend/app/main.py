"""AegisMed AI FastAPI Application."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .engines.orchestrator import generate_orchestrator_brief
from .models import (
    EmergencyCase,
    EmergencyRequestCreate,
    ForecastResult,
    OrchestratorBrief,
    OrchestratorRequest,
    SessionRequest,
    SessionResponse,
    SimulationStepResponse,
    TransferDecision,
    TransferRecommendation,
    UserRole,
)
from .security import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    create_token,
    get_current_actor,
    require_roles,
)
from .store import store

app = FastAPI(
    title="AegisMed AI — Unified Emergency & Supply-Chain Shield",
    version="1.0.0",
    description="Combines MediLink CARE real-time coordination with MediStock AI ML/MILP supply intelligence.",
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
    return {"status": "healthy", "service": "aegismed-ai", "mode": "synthetic-demo"}


@app.post("/api/auth/session", response_model=SessionResponse)
def create_session(req: SessionRequest) -> SessionResponse:
    """Issue a signed HMAC session token for one of the 5 platform roles."""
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
    """Return full unified digital twin state: facilities, batches, ambulances, emergencies, forecasts, transfers."""
    _ = actor
    forecasts, transfers = store.refresh_intelligence()
    return {
        "facilities": list(store.facilities.values()),
        "batches": store.batches,
        "ambulances": store.ambulances,
        "emergencies": store.emergencies,
        "forecasts": forecasts,
        "transfers": transfers,
        "audit_log": store.audit_log[:25],
        "simulation_step": store.simulation_step,
    }


@app.post("/api/emergencies", response_model=EmergencyCase, status_code=status.HTTP_201_CREATED)
def create_emergency(
    req: EmergencyRequestCreate,
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.PATIENT, UserRole.AMBULANCE, UserRole.DOCTOR, UserRole.ADMIN)
    ),
) -> EmergencyCase:
    """Create an emergency SOS and route via surge-aware hospital + ambulance matching."""
    role, name = actor
    return store.create_emergency(req, role.value, name)


@app.get("/api/forecasts", response_model=list[ForecastResult])
def list_forecasts(
    actor: tuple[UserRole, str] = Depends(get_current_actor),
) -> list[ForecastResult]:
    """Run and return ML stockout forecasts & anomaly flags."""
    _ = actor
    return store.get_forecasts()


@app.post("/api/optimizer/run", response_model=list[TransferRecommendation])
def run_optimizer(
    actor: tuple[UserRole, str] = Depends(
        require_roles(UserRole.HOSPITAL, UserRole.DOCTOR, UserRole.ADMIN)
    ),
) -> list[TransferRecommendation]:
    """Re-run the SciPy HiGHS MILP redistribution optimizer."""
    _ = actor
    _, transfers = store.refresh_intelligence()
    return transfers


@app.post("/api/transfers/{transfer_id}/decide", response_model=TransferRecommendation)
def decide_transfer(
    transfer_id: str,
    body: TransferDecision,
    actor: tuple[UserRole, str] = Depends(require_roles(UserRole.DOCTOR, UserRole.ADMIN)),
) -> TransferRecommendation:
    """Approve, reject, or escalate a MILP transfer recommendation (Doctor/Admin only)."""
    role, name = actor
    updated = store.decide_transfer(transfer_id, body.decision, body.note, role.value, name)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")
    return updated


@app.post("/api/orchestrator/brief", response_model=OrchestratorBrief)
async def orchestrator_brief(
    req: OrchestratorRequest,
    actor: tuple[UserRole, str] = Depends(get_current_actor),
) -> OrchestratorBrief:
    """Run the 5-Agent Central Orchestrator with RAG and optional Gemini synthesis."""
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


@app.post("/api/simulation/step", response_model=SimulationStepResponse)
def simulation_step(
    actor: tuple[UserRole, str] = Depends(require_roles(UserRole.ADMIN, UserRole.DOCTOR)),
) -> SimulationStepResponse:
    """Advance the 9-step live crisis simulation."""
    role, name = actor
    return store.run_next_simulation_step(role.value, name)


@app.post("/api/simulation/reset")
def simulation_reset(
    actor: tuple[UserRole, str] = Depends(require_roles(UserRole.ADMIN)),
) -> dict[str, str]:
    """Reset the synthetic demo network to initial baseline."""
    _ = actor
    store.reset_demo()
    return {"status": "reset", "simulation_step": "0"}
