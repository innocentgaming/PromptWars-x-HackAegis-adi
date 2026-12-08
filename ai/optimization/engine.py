"""SciPy HiGHS MILP redistribution optimizer over live DB state."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from database.models import HospitalModel, InventoryBatchModel, MedicineModel


def compute_milp_recommendations(
    hospitals: list[HospitalModel],
    medicines: list[MedicineModel],
    batches: list[InventoryBatchModel],
    forecasts: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Solve constrained inter-hospital transfers using SciPy HiGHS MILP."""
    today = datetime.now(UTC).date().isoformat()
    hosp_map = {h.id: h for h in hospitals}
    med_map = {m.item_id: m for m in medicines}
    fc_map = {(str(f["facility_id"]), str(f["item_id"])): f for f in forecasts}

    recs: list[dict[str, object]] = []
    for item_id, med in med_map.items():
        valid_batches = [
            b for b in batches if b.item_id == item_id and b.expiry_date >= today and b.quantity > 0
        ]
        if not valid_batches:
            continue

        fac_batches: dict[str, list[InventoryBatchModel]] = {}
        for b in valid_batches:
            fac_batches.setdefault(b.facility_id, []).append(b)
        for grp in fac_batches.values():
            grp.sort(key=lambda x: x.expiry_date)

        donors: list[tuple[str, int]] = []
        recipients: list[tuple[str, int, str]] = []
        for fac_id, grp in fac_batches.items():
            fac = hosp_map.get(fac_id)
            if not fac or (med.cold_chain_required and not fac.cold_chain_capable):
                continue
            stock = sum(b.quantity for b in grp)
            safety = max(b.safety_stock for b in grp)
            fc = fc_map.get((fac_id, item_id))
            if fc and fc["risk_level"] in {"critical", "warning"}:
                deficit = max(2, int(safety * 1.4) - stock)
                if deficit > 0:
                    recipients.append((fac_id, deficit, f"{fc['days_remaining']}d runway"))
            elif stock > int(safety * 1.2) + 2:
                surplus = stock - math.ceil(safety * 1.15)
                if surplus >= 2:
                    donors.append((fac_id, surplus))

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
            bounds=Bounds(lb=np.zeros(n), ub=np.full(n, 500.0)),
            constraints=LinearConstraint(np.asarray(rows, dtype=float), lb, ub),
        )
        if not res.success or res.x is None:
            continue

        for k, val in enumerate(res.x):
            qty = round(float(val))
            if qty <= 0:
                continue
            d_i, r_i, cost = pairs[k]
            d_id = donors[d_i][0]
            r_id, _, reason = recipients[r_i]
            best_batch = fac_batches[d_id][0]
            recs.append(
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
                    "cold_chain_verified": (not med.cold_chain_required) or (
                        hosp_map[d_id].cold_chain_capable and hosp_map[r_id].cold_chain_capable
                    ),
                    "urgency_reason": reason,
                    "assumptions": "SciPy HiGHS MILP: donor retains >=115% safety stock; FEFO earliest valid batch.",
                    "status": "recommended",
                }
            )
    return recs
