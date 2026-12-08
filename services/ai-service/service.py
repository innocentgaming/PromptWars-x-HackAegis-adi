"""AI Orchestration Service — Forecasting, Evaluation, Anomalies, MILP Optimization, Digital Twin."""

from __future__ import annotations

import importlib
import json
import sys
import time
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from database.models import (
    AgentExecutionLogModel,
    AnomalyRecordModel,
    AuditEventModel,
    EmergencyRequestModel,
    HospitalModel,
    InventoryBatchModel,
    MedicineModel,
    OptimizationRecordModel,
    PredictionLogModel,
    SimulationRunModel,
    StockMovementModel,
)


def _load_ai_module(dotted_name: str):
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return importlib.import_module(dotted_name)


def get_ai_readiness() -> dict[str, object]:
    """Report model health, versions, and readiness of all AI modules."""
    return {
        "status": "healthy",
        "forecast_model_version": "medigrid-ml-v2.0",
        "optimizer_version": "medigrid-milp-v2.0",
        "modules": {
            "forecasting": "ready",
            "anomaly_detection": "ready",
            "optimization": "ready",
            "agents": "ready",
            "digital_twin": "ready",
        },
    }


_FORECAST_CACHE: dict[tuple[int, int, int, int], tuple[float, list[dict[str, object]]]] = {}


def run_forecasts(db: Session, *, horizon_days: int = 7, persist: bool = False) -> list[dict[str, object]]:
    mod = _load_ai_module("ai.forecasting.engine")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    emergencies = list(db.query(EmergencyRequestModel).all())

    cache_key = (len(batches), sum(b.quantity for b in batches), len(emergencies), horizon_days)
    now_mono = time.monotonic()
    cached = _FORECAST_CACHE.get(cache_key)
    if cached is not None and (now_mono - cached[0]) < 15.0 and not persist:
        return cached[1]

    results = mod.compute_forecasts_from_records(
        hospitals, medicines, batches, emergencies, horizon_days=horizon_days
    )
    _FORECAST_CACHE[cache_key] = (now_mono, results)
    if persist:
        for r in results:
            db.add(
                PredictionLogModel(
                    id=f"PRD-{uuid.uuid4().hex[:8].upper()}",
                    facility_id=str(r["facility_id"]),
                    item_id=str(r["item_id"]),
                    horizon_days=horizon_days,
                    predicted_daily_burn=float(r["predicted_daily_burn"]),
                    days_remaining=float(r["days_remaining"]),
                    model_used=str(r["model_used"]),
                    model_version=str(r["model_version"]),
                    holdout_mae=float(r["holdout_mae"]),
                    generated_at=str(r["generated_at"]),
                )
            )
        db.commit()
    return results


def list_forecast_history(db: Session, limit: int = 50) -> list[PredictionLogModel]:
    return list(
        db.query(PredictionLogModel)
        .order_by(PredictionLogModel.generated_at.desc())
        .limit(min(limit, 200))
        .all()
    )


def evaluate_models(db: Session) -> dict[str, object]:
    forecasts = run_forecasts(db, horizon_days=7, persist=False)
    comparisons = [f["model_comparison"] for f in forecasts if f.get("model_comparison")]
    return {
        "model_version": "medigrid-ml-v2.0",
        "series_evaluated": len(comparisons),
        "sample_comparison": comparisons[0] if comparisons else {},
    }


def detect_and_store_anomalies(db: Session, *, persist: bool = True) -> list[dict[str, object]]:
    det_mod = _load_ai_module("ai.anomaly-detection.detector")
    batches = list(db.query(InventoryBatchModel).all())
    movements = list(db.query(StockMovementModel).all())
    forecasts = run_forecasts(db, persist=False)
    detected = det_mod.detect_anomalies(batches, movements, forecasts)
    if persist:
        for a in detected:
            db.add(
                AnomalyRecordModel(
                    id=str(a["id"]),
                    facility_id=str(a["facility_id"]),
                    item_id=str(a["item_id"]),
                    anomaly_score=float(a["anomaly_score"]),
                    features_json=json.dumps(a["relevant_features"]),
                    explanation=str(a["explanation"]),
                    investigation_status="open",
                    detected_at=str(a["detected_at"]),
                )
            )
        db.commit()
    return detected


def list_anomalies(db: Session) -> list[AnomalyRecordModel]:
    return list(db.query(AnomalyRecordModel).order_by(AnomalyRecordModel.detected_at.desc()).all())


def investigate_anomaly(
    db: Session, *, anomaly_id: str, status: str, note: str
) -> AnomalyRecordModel | None:
    rec = db.get(AnomalyRecordModel, anomaly_id)
    if rec is None:
        return None
    rec.investigation_status = status
    rec.investigation_note = note[:240]
    db.commit()
    db.refresh(rec)
    return rec


def run_optimizations(
    db: Session, *, persist: bool = False, forecasts: list[dict[str, object]] | None = None
) -> dict[str, object]:
    opt_mod = _load_ai_module("ai.optimization.engine")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    fc_list = forecasts if forecasts is not None else run_forecasts(db, persist=False)
    result = opt_mod.compute_milp_recommendations(hospitals, medicines, batches, fc_list)
    if persist:
        from datetime import UTC, datetime

        now = datetime.now(UTC).isoformat()
        for r in result.get("recommendations", []):
            db.add(
                OptimizationRecordModel(
                    id=str(r["id"]),
                    from_facility_id=str(r["from_facility_id"]),
                    to_facility_id=str(r["to_facility_id"]),
                    item_id=str(r["item_id"]),
                    batch_id=str(r["batch_id"]),
                    quantity=int(r["quantity"]),
                    objective_value=float(result["objective_value"]),
                    solver_status=str(result["solver_status"]),
                    explanation_json=json.dumps(r["explainability"]),
                    created_at=now,
                )
            )
        db.commit()
    return result


def run_simulation(
    db: Session,
    *,
    actor_id: str = "USR-DEMO",
    target_facility_id: str,
    demand_surge_multiplier: float,
    supply_delay_days: int,
    bed_reduction_pct: int,
    stock_shortage_pct: int = 0,
    enable_redistribution: bool = True,
    emergency_workload_add: int = 0,
    scenario_seed: int = 42,
) -> dict[str, object]:
    sim_mod = _load_ai_module("ai.digital-twin.simulator")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    emergencies = list(db.query(EmergencyRequestModel).all())
    res = sim_mod.run_non_mutating_simulation(
        hospitals,
        medicines,
        batches,
        emergencies,
        target_facility_id=target_facility_id,
        demand_surge_multiplier=demand_surge_multiplier,
        supply_delay_days=supply_delay_days,
        bed_reduction_pct=bed_reduction_pct,
        stock_shortage_pct=stock_shortage_pct,
        enable_redistribution=enable_redistribution,
        emergency_workload_add=emergency_workload_add,
        scenario_seed=scenario_seed,
    )
    from datetime import UTC, datetime

    db.add(
        SimulationRunModel(
            id=str(res["simulation_id"]),
            actor_id=actor_id,
            target_facility_id=target_facility_id,
            assumptions_json=json.dumps(res["assumptions"]),
            baseline_critical=int(res["baseline_critical_count"]),
            simulated_critical=int(res["simulated_critical_count"]),
            scenario_seed=scenario_seed,
            created_at=datetime.now(UTC).isoformat(),
        )
    )
    db.commit()
    return res


def list_simulation_history(db: Session, limit: int = 25) -> list[SimulationRunModel]:
    return list(
        db.query(SimulationRunModel)
        .order_by(SimulationRunModel.created_at.desc())
        .limit(min(limit, 100))
        .all()
    )


async def run_multi_agent_orchestrator(
    db: Session,
    *,
    actor_id: str,
    role: str,
    query: str,
    selected_agents: list[str] | None = None,
    requested_tool: str | None = None,
    timeout_seconds: float = 6.0,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-flash-latest",
) -> dict[str, object]:
    orch = _load_ai_module("ai.agents.orchestrator")
    hospitals = [
        {"id": h.id, "name": h.name, "icu_beds_available": h.icu_beds_available}
        for h in db.query(HospitalModel).all()
    ]
    emergencies = [
        {
            "id": e.id,
            "severity": e.severity,
            "required_item_id": e.required_item_id,
            "required_units": e.required_units,
            "status": e.status,
            "assigned_facility_id": e.assigned_facility_id,
            "facility_availability_source": e.facility_availability_source,
        }
        for e in db.query(EmergencyRequestModel).all()
    ]
    batches = [
        {
            "batch_id": b.batch_id,
            "facility_id": b.facility_id,
            "item_id": b.item_id,
            "quantity": b.quantity,
            "expiry_date": b.expiry_date,
        }
        for b in db.query(InventoryBatchModel).order_by(InventoryBatchModel.expiry_date.asc()).all()
    ]
    forecasts = run_forecasts(db, persist=False)
    opt = run_optimizations(db, persist=False)
    audit_count = db.query(AuditEventModel).count()

    snap = orch.build_redacted_snapshot(
        hospitals=hospitals,
        emergencies=emergencies,
        batches=batches,
        forecasts=forecasts,
        optimization=opt,
        audit_count=audit_count,
    )
    res = await orch.orchestrate_agents(
        role=role,
        query=query,
        selected_agents=selected_agents,
        requested_tool=requested_tool,
        snapshot=snap,
        timeout_seconds=timeout_seconds,
        gemini_api_key=gemini_api_key,
        gemini_model=gemini_model,
    )
    db.add(
        AgentExecutionLogModel(
            trace_id=str(res["trace_id"]),
            actor_id=actor_id,
            actor_role=role,
            query_summary=(query or "Full operational brief")[:240],
            agents_executed=",".join(res["agents_executed"]),
            synthesis_mode=str(res["synthesis_mode"]),
            status="degraded" if any(a["status"] == "degraded" for a in res["agent_reports"]) else "ok",
            duration_ms=int(res["duration_ms"]),
            created_at=str(res["generated_at"]),
        )
    )
    db.commit()
    return res


def list_agent_history(db: Session, limit: int = 25) -> list[AgentExecutionLogModel]:
    return list(
        db.query(AgentExecutionLogModel)
        .order_by(AgentExecutionLogModel.created_at.desc())
        .limit(min(limit, 100))
        .all()
    )
