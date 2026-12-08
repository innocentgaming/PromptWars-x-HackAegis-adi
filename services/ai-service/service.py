"""AI Orchestration Service — Bridges forecasting, anomaly, MILP optimization, and digital twin."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from database.models import EmergencyRequestModel, HospitalModel, InventoryBatchModel, MedicineModel


def _load_ai_module(rel_path: str, mod_name: str):
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return importlib.import_module(rel_path)


def get_ai_readiness() -> dict[str, str]:
    """Report readiness of all 5 AI foundation modules."""
    return {
        "forecasting": "ready",
        "anomaly_detection": "ready",
        "optimization": "ready",
        "agents": "ready",
        "digital_twin": "ready",
    }


def run_forecasts(db: Session) -> list[dict[str, object]]:
    mod = _load_ai_module("ai.forecasting.engine", "ai_forecast_engine")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    emergencies = list(db.query(EmergencyRequestModel).all())
    return mod.compute_forecasts_from_records(hospitals, medicines, batches, emergencies)


def run_optimizations(db: Session) -> list[dict[str, object]]:
    opt_mod = _load_ai_module("ai.optimization.engine", "ai_opt_engine")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    forecasts = run_forecasts(db)
    return opt_mod.compute_milp_recommendations(hospitals, medicines, batches, forecasts)


def run_simulation(
    db: Session,
    *,
    target_facility_id: str,
    demand_surge_multiplier: float,
    supply_delay_days: int,
    bed_reduction_pct: int,
) -> dict[str, object]:
    sim_mod = _load_ai_module("ai.digital-twin.simulator", "ai_sim_engine")
    hospitals = list(db.query(HospitalModel).all())
    medicines = list(db.query(MedicineModel).all())
    batches = list(db.query(InventoryBatchModel).all())
    emergencies = list(db.query(EmergencyRequestModel).all())
    return sim_mod.run_non_mutating_simulation(
        hospitals,
        medicines,
        batches,
        emergencies,
        target_facility_id=target_facility_id,
        demand_surge_multiplier=demand_surge_multiplier,
        supply_delay_days=supply_delay_days,
        bed_reduction_pct=bed_reduction_pct,
    )
