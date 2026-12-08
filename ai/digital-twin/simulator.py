"""Non-mutating What-If Digital Twin simulator."""

from __future__ import annotations

import copy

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
    demand_surge_multiplier: float,
    supply_delay_days: int,
    bed_reduction_pct: int,
) -> dict[str, object]:
    """Run What-If scenario on deep-copied records without modifying live DB."""
    sim_hospitals = copy.deepcopy(hospitals)
    sim_batches = copy.deepcopy(batches)

    target_hosp = next((h for h in sim_hospitals if h.id == target_facility_id), None)
    if target_hosp is None:
        raise LookupError("Target hospital not found.")

    baseline_fc = compute_forecasts_from_records(hospitals, medicines, batches, emergencies)
    baseline_crit = len([f for f in baseline_fc if f["risk_level"] == "critical"])

    target_hosp.icu_beds_available = max(
        0, round(target_hosp.icu_beds_available * (1.0 - bed_reduction_pct / 100.0))
    )
    for b in sim_batches:
        if b.facility_id == target_facility_id:
            b.quantity = max(
                0,
                round(b.quantity / max(1.0, demand_surge_multiplier)) - supply_delay_days * 2,
            )

    sim_fc = compute_forecasts_from_records(sim_hospitals, medicines, sim_batches, emergencies)
    sim_opt_res = compute_milp_recommendations(sim_hospitals, medicines, sim_batches, sim_fc)
    sim_opts = list(sim_opt_res.get("recommendations", []))  # type: ignore[arg-type]
    sim_crit = len([f for f in sim_fc if f["risk_level"] == "critical"])

    return {
        "hypothetical_label": "HYPOTHETICAL SIMULATION — OPERATIONAL DATA UNMODIFIED",
        "target_facility_name": target_hosp.name,
        "projected_icu_beds_available": target_hosp.icu_beds_available,
        "baseline_critical_count": baseline_crit,
        "simulated_critical_count": sim_crit,
        "simulated_optimizations_needed": len(sim_opts),
        "simulated_forecasts": sim_fc,
        "simulated_optimizations": sim_opts,
    }
