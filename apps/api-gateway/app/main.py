"""MediGrid AI API Gateway Entrypoint."""

from __future__ import annotations

import importlib.util
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from schemas import UserRole
from sqlalchemy.orm import Session

from database.connection import SessionLocal, check_db_health, get_db
from database.seeds.seed_data import seed_database

from .config import get_settings
from .errors import http_exception_handler, validation_exception_handler
from .logging_config import configure_logging
from .security import GatewayHardeningMiddleware, create_token, get_current_actor, require_roles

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
ai_svc = _load_service("services/ai-service/service.py", "ai_svc")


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


class SessionRequest(BaseModel):
    role: UserRole
    actor_name: str = Field(default="Demo Operator", min_length=2, max_length=60)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness health check."""
    return {"status": "healthy", "service": "api-gateway", "version": settings.APP_VERSION}


@app.get("/health/db")
def health_db() -> dict[str, object]:
    """Database connectivity readiness check."""
    ok = check_db_health()
    if not ok:
        raise HTTPException(status_code=503, detail="Database connectivity check failed.")
    return {"status": "healthy", "database": "connected"}


@app.post("/api/v1/auth/session")
def create_demo_session(req: SessionRequest) -> dict[str, object]:
    """Issue a signed session token for one of the 6 PRD roles."""
    token = create_token(req.role, req.actor_name)
    return {"token": token, "role": req.role.value, "actor_name": req.actor_name}


@app.get("/api/v1/hospitals")
def get_hospitals(
    actor: Annotated[tuple[UserRole, str], Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "id": h.id,
            "name": h.name,
            "city_zone": h.city_zone,
            "icu_beds_available": h.icu_beds_available,
            "icu_beds_total": h.icu_beds_total,
            "availability_source": h.availability_source,
        }
        for h in healthcare_svc.list_hospitals(db)
    ]


@app.get("/api/v1/patients")
def get_patients(
    actor: Annotated[
        tuple[UserRole, str],
        Depends(
            require_roles(
                UserRole.SYSTEM_ADMIN,
                UserRole.HOSPITAL_ADMIN,
                UserRole.DOCTOR,
                UserRole.EMERGENCY_COORDINATOR,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {"id": p.id, "alias": p.alias, "blood_group": p.blood_group, "status": p.status}
        for p in healthcare_svc.list_patients(db)
    ]


@app.get("/api/v1/inventory/batches")
def get_inventory_batches(
    actor: Annotated[tuple[UserRole, str], Depends(get_current_actor)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    _ = actor
    return [
        {
            "batch_id": b.batch_id,
            "facility_id": b.facility_id,
            "item_id": b.item_id,
            "item_name": b.item_name,
            "quantity": b.quantity,
            "expiry_days": b.expiry_days,
        }
        for b in inventory_svc.list_batches_fefo(db)
    ]


@app.get("/api/v1/ai/status")
def get_ai_status(
    actor: Annotated[tuple[UserRole, str], Depends(get_current_actor)],
) -> dict[str, str]:
    _ = actor
    return ai_svc.get_ai_readiness()
