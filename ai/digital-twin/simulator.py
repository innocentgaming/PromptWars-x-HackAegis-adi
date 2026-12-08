"""Isolated, Reproducible 6-Scenario Digital Twin Simulator (Phase 6)."""

from __future__ import annotations

import copy
import uuid
from datetime import UTC, datetime

from database.models import EmergencyRequestModel, HospitalModel, InventoryBatchModel, MedicineModel

from ..forecasting.engine import compute_forecasts_from_records
from ..optimization.engine import compute_milp_recommendations


def run_non_mutating_simulation(
    hospitals: list[HospitalModel],
    medicines: list[MedicineModel],
    batches: list[InventoryBatchModel],
    emergencies: list[EmergencyRequestModel],
    *,
    target_facility_id: str,
    demand_surge_multiplier: float = 1.5,
    supply_delay_days: int = 0,
    bed_reduction_pct: int = 0,
    stock_shortage_pct: int = 0,
    enable_redistribution: bool = True,
    emergency_workload_add: int = 0,
    scenario_seed: int = 42,
) -> dict[str, object]:
    """Run all 6 What-If scenarios on deep-copied records without modifying live DB."""
    sim_hospitals = copy.deepcopy(hospitals)
    sim_batches = copy.deepcopy(batches)
    sim_emergencies = copy.deepcopy(emergencies)

    target_hosp = next((h for h in sim_hospitals if h.id == target_facility_id), None)
    if target_hosp is None:
        raise LookupError("Target hospital not found.")

    baseline_fc = compute_forecasts_from_records(hospitals, medicines, batches, emergencies)
    baseline_crit = len([f for f in baseline_fc if f["risk_level"] == "critical"])

    # Scenario 3: Hospital capacity decreases
    target_hosp.icu_beds_available = max(
        0, round(target_hosp.icu_beds_available * (1.0 - bed_reduction_pct / 100.0))
    )

    # Scenarios 1, 2 & 4: Demand increase, supplier delay, medicine shortage
    for b in sim_batches:
        if b.facility_id == target_facility_id:
            reduced = round(b.quantity * (1.0 - stock_shortage_pct / 100.0))
            b.quantity = max(
                0,
                round(reduced / max(1.0, demand_surge_multiplier)) - supply_delay_days * 2,
            )

    # Scenario 6: Emergency workload increases
    for idx in range(emergency_workload_add):
        sim_emergencies.append(
            EmergencyRequestModel(
                id=f"SIM-SOS-{idx}",
                organization_id=target_hosp.organization_id,
                patient_alias="Hypothetical-Patient",
                condition="Simulated Surge",
                severity="critical",
                required_item_id="INSULIN",
                required_units=3,
                assigned_facility_id=target_facility_id,
                facility_availability_source="reported",
                status="CREATED",
                created_at=datetime.now(UTC).isoformat(),
                updated_at=datetime.now(UTC).isoformat(),
            )
        )

    sim_fc = compute_forecasts_from_records(sim_hospitals, medicines, sim_batches, sim_emergencies)
    # Scenario 5: Optional inventory redistribution
    if enable_redistribution:
        sim_opt_res = compute_milp_recommendations(sim_hospitals, medicines, sim_batches, sim_fc)
        sim_opts = list(sim_opt_res.get("recommendations", []))  # type: ignore[arg-type]
    else:
        sim_opts = []

    sim_crit = len([f for f in sim_fc if f["risk_level"] == "critical"])

    return {
        "simulation_id": f"SIM-{uuid.uuid4().hex[:6].upper()}",
        "hypothetical_label": "HYPOTHETICAL SIMULATION — OPERATIONAL DATA UNMODIFIED",
        "is_live_availability": False,
        "scenario_seed": scenario_seed,
        "target_facility_name": target_hosp.name,
        "assumptions": {
            "demand_surge_multiplier": demand_surge_multiplier,
            "supply_delay_days": supply_delay_days,
            "bed_reduction_pct": bed_reduction_pct,
            "stock_shortage_pct": stock_shortage_pct,
            "enable_redistribution": enable_redistribution,
            "emergency_workload_add": emergency_workload_add,
        },
        "projected_icu_beds_available": target_hosp.icu_beds_available,
        "baseline_critical_count": baseline_crit,
        "simulated_critical_count": sim_crit,
        "simulated_optimizations_needed": len(sim_opts),
        "simulated_forecasts": sim_fc,
        "simulated_optimizations": sim_opts,
    }
