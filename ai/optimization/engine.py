"""SciPy HiGHS MILP Redistribution Optimizer with Hard Constraints & Infeasibility Explanations."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from database.models import HospitalModel, InventoryBatchModel, MedicineModel

ALGORITHM_VERSION = "medigrid-milp-v2.0"
MAX_CORRIDOR_CAPACITY = 200


def compute_milp_recommendations(
    hospitals: list[HospitalModel],
    medicines: list[MedicineModel],
    batches: list[InventoryBatchModel],
    forecasts: list[dict[str, object]],
    *,
    reference_date: str | None = None,
) -> dict[str, object]:
    """
    Solve constrained inter-hospital transfers using SciPy HiGHS MILP.
    Never silently relaxes safety stock, expiry, or cold-chain constraints.
    """
    ref_day = datetime.strptime(reference_date, "%Y-%m-%d").date() if reference_date else datetime.now(UTC).date()
    min_expiry = (ref_day + timedelta(days=7)).isoformat()

    hosp_map = {h.id: h for h in hospitals}
    med_map = {m.item_id: m for m in medicines}
    fc_map = {(str(f["facility_id"]), str(f["item_id"])): f for f in forecasts}

    recommendations: list[dict[str, object]] = []
    total_obj = 0.0
    total_shortage_reduced = 0
    infeasible_reasons: list[str] = []

    for item_id, med in med_map.items():
        valid_batches = [
            b for b in batches if b.item_id == item_id and b.expiry_date >= min_expiry and b.quantity > 0
        ]
        fac_batches: dict[str, list[InventoryBatchModel]] = {}
        for b in valid_batches:
            fac_batches.setdefault(b.facility_id, []).append(b)
        for grp in fac_batches.values():
            grp.sort(key=lambda x: (x.expiry_date, x.batch_id))

        donors: list[tuple[str, int]] = []
        recipients: list[tuple[str, int, str]] = []

        for fac_id, grp in fac_batches.items():
            fac = hosp_map.get(fac_id)
            if not fac:
                continue
            if med.cold_chain_required and not fac.cold_chain_capable:
                infeasible_reasons.append(
                    f"{fac.name} lacks cold-chain capability for {med.item_name}; excluded by hard constraint."
                )
                continue
            stock = sum(b.quantity for b in grp)
            safety = max(b.safety_stock for b in grp)
            fc = fc_map.get((fac_id, item_id))
            if fc and fc["risk_level"] in {"critical", "warning"}:
                deficit = max(2, math.ceil(safety * 1.4) - stock)
                if deficit > 0:
                    recipients.append((fac_id, deficit, f"{fc['days_remaining']}d runway"))
            elif stock > math.ceil(safety * 1.15) + 1:
                surplus = stock - math.ceil(safety * 1.15)
                if surplus >= 2:
                    donors.append((fac_id, surplus))

        if recipients and not donors:
            infeasible_reasons.append(
                f"{med.item_name}: {len(recipients)} facility(s) need stock, but no eligible donor has surplus above 115% safety stock."
            )
            continue

        if not donors or not recipients:
            continue

        pairs: list[tuple[int, int, float]] = []
        for d_i, (d_id, _) in enumerate(donors):
            for r_i, (r_id, _, _) in enumerate(recipients):
                if d_id != r_id:
                    dist = math.hypot(hosp_map[d_id].x - hosp_map[r_id].x, hosp_map[d_id].y - hosp_map[r_id].y)
                    pairs.append((d_i, r_i, round(2.0 + dist * 0.3, 2)))
        if not pairs:
            continue

        n = len(pairs)
        c = np.asarray([cost - 100.0 for _, _, cost in pairs], dtype=float)
        rows, lb, ub = [], [], []
        for d_i, (_, surplus) in enumerate(donors):
            rows.append([1.0 if pd == d_i else 0.0 for pd, _, _ in pairs])
            lb.append(0.0)
            ub.append(float(surplus))
        for r_i, (_, deficit, _) in enumerate(recipients):
            rows.append([1.0 if pr == r_i else 0.0 for _, pr, _ in pairs])
            lb.append(0.0)
            ub.append(float(deficit))

        res = milp(
            c=c,
            integrality=np.ones(n, dtype=int),
            bounds=Bounds(lb=np.zeros(n), ub=np.full(n, float(MAX_CORRIDOR_CAPACITY))),
            constraints=LinearConstraint(np.asarray(rows, dtype=float), lb, ub),
        )
        if not res.success or res.x is None:
            infeasible_reasons.append(f"{med.item_name}: MILP solver status={res.status} ({res.message}).")
            continue

        total_obj += float(res.fun)
        for k, val in enumerate(res.x):
            qty = round(float(val))
            if qty <= 0:
                continue
            d_i, r_i, cost = pairs[k]
            d_id = donors[d_i][0]
            r_id, _, reason = recipients[r_i]
            best_batch = fac_batches[d_id][0]
            total_shortage_reduced += qty
            recommendations.append(
                {
                    "id": f"OPT-{uuid.uuid4().hex[:6].upper()}",
                    "from_facility_id": d_id,
                    "from_facility_name": hosp_map[d_id].name,
                    "to_facility_id": r_id,
                    "to_facility_name": hosp_map[r_id].name,
                    "item_id": item_id,
                    "item_name": med.item_name,
                    "batch_id": best_batch.batch_id,
                    "quantity": qty,
                    "estimated_cost": round(qty * cost, 2),
                    "cold_chain_verified": (not med.cold_chain_required)
                    or (hosp_map[d_id].cold_chain_capable and hosp_map[r_id].cold_chain_capable),
                    "urgency_reason": reason,
                    "explainability": {
                        "what": f"Transfer {qty} units of {med.item_name} (batch {best_batch.batch_id}) from {hosp_map[d_id].name} to {hosp_map[r_id].name}.",
                        "why": f"Recipient risk ({reason}); donor retains >=115% safety stock.",
                        "assumptions": "Static transit cost; FEFO >=7d shelf life; cold-chain verified.",
                        "algorithm_version": ALGORITHM_VERSION,
                        "limitations": "Requires authorized human approval before stock movement.",
                    },
                    "status": "recommended",
                }
            )

    if recommendations:
        solver_status = "optimal"
    elif infeasible_reasons:
        solver_status = "infeasible"
    else:
        solver_status = "no_transfer_needed"

    return {
        "solver_status": solver_status,
        "objective_value": round(total_obj, 2),
        "expected_shortage_reduction": total_shortage_reduced,
        "constraint_summary": [
            "Donor safety stock >= 115% preserved",
            "FEFO post-transit shelf life >= 7 days",
            "Cold-chain (2-8C) facility compatibility enforced",
            f"Corridor capacity <= {MAX_CORRIDOR_CAPACITY} units",
        ],
        "infeasibility_explanation": " | ".join(infeasible_reasons) if infeasible_reasons else None,
        "algorithm_version": ALGORITHM_VERSION,
        "recommendations": recommendations,
    }
