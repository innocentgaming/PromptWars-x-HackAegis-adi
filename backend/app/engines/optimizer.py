"""SciPy HiGHS MILP constraint-based medical supply redistribution optimizer."""

from __future__ import annotations

import math
import uuid

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from ..models import (
    Facility,
    ForecastResult,
    MedicineBatch,
    RiskLevel,
    TransferRecommendation,
    TransferStatus,
)


def _distance(a: Facility, b: Facility) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def run_milp_optimizer(
    facilities: dict[str, Facility],
    batches: list[MedicineBatch],
    forecasts: list[ForecastResult],
) -> list[TransferRecommendation]:
    """Compute optimal FEFO + cold-chain safe transfers using SciPy HiGHS MILP."""
    recommendations: list[TransferRecommendation] = []
    items = sorted({b.item_id for b in batches})

    forecast_map = {(f.facility_id, f.item_id): f for f in forecasts}

    for item_id in items:
        item_batches = [b for b in batches if b.item_id == item_id and b.expiry_days > 7]
        if not item_batches:
            continue

        # Aggregate stock & safety per facility for this item
        fac_stock: dict[str, int] = {}
        fac_safety: dict[str, int] = {}
        fac_batches: dict[str, list[MedicineBatch]] = {}
        for b in item_batches:
            fac_stock[b.facility_id] = fac_stock.get(b.facility_id, 0) + b.quantity
            fac_safety[b.facility_id] = max(fac_safety.get(b.facility_id, 0), b.safety_stock)
            fac_batches.setdefault(b.facility_id, []).append(b)

        # Sort batches per facility by FEFO (earliest expiry first)
        for fb in fac_batches.values():
            fb.sort(key=lambda x: x.expiry_days)

        cold_required = any(b.cold_chain_required for b in item_batches)
        unit_cost = item_batches[0].unit_cost
        item_name = item_batches[0].item_name

        # Identify needy recipients (critical or warning) and eligible donors
        recipients: list[tuple[str, int, str]] = []
        donors: list[tuple[str, int]] = []

        for fac_id, stock in fac_stock.items():
            fac = facilities[fac_id]
            if cold_required and not fac.cold_chain_capable:
                continue
            fc = forecast_map.get((fac_id, item_id))
            target_buffer = math.ceil((fc.predicted_daily_burn * 4.5) if fc else fac_safety[fac_id] * 1.4)
            desired_floor = max(fac_safety[fac_id], target_buffer)

            if fc and fc.risk_level in {RiskLevel.CRITICAL, RiskLevel.WARNING} and stock < desired_floor:
                deficit = max(2, desired_floor - stock)
                reason = (
                    f"{fc.days_remaining:.1f}d runway (surge +{fc.surge_uplift_pct:.0f}%)"
                    if fc.surge_uplift_pct > 0
                    else f"{fc.days_remaining:.1f}d runway below safety buffer"
                )
                recipients.append((fac_id, deficit, reason))
            elif stock > fac_safety[fac_id] + 4:
                # Donor keeps safety_stock + 20% buffer
                surplus = max(0, stock - math.ceil(fac_safety[fac_id] * 1.15))
                if surplus >= 2:
                    donors.append((fac_id, surplus))

        if not recipients or not donors:
            continue

        # Build MILP variables: x_{d, r} = integer units from donor d to recipient r
        pairs: list[tuple[int, int, float]] = []
        for d_idx, (d_id, _) in enumerate(donors):
            for r_idx, (r_id, _, _) in enumerate(recipients):
                if d_id == r_id:
                    continue
                dist = _distance(facilities[d_id], facilities[r_id])
                transport_cost = round(1.5 + dist * 0.35 + unit_cost * 0.1, 3)
                pairs.append((d_idx, r_idx, transport_cost))

        if not pairs:
            continue

        n_vars = len(pairs)
        # Objective: minimize transport cost while rewarding fulfilling demand (negative reward per unit moved)
        # Net c_k = transport_cost - 100.0 so solver maximizes safe fulfillment at minimum cost
        c = np.asarray([cost - 100.0 for (_, _, cost) in pairs], dtype=float)

        rows: list[np.ndarray] = []
        lb: list[float] = []
        ub: list[float] = []

        # Donor capacity constraints
        for d_idx, (_, surplus) in enumerate(donors):
            row = np.zeros(n_vars, dtype=float)
            for k, (pd, _, _) in enumerate(pairs):
                if pd == d_idx:
                    row[k] = 1.0
            rows.append(row)
            lb.append(0.0)
            ub.append(float(surplus))

        # Recipient demand cap constraints
        for r_idx, (_, deficit, _) in enumerate(recipients):
            row = np.zeros(n_vars, dtype=float)
            for k, (_, pr, _) in enumerate(pairs):
                if pr == r_idx:
                    row[k] = 1.0
            rows.append(row)
            lb.append(0.0)
            ub.append(float(deficit))

        A = np.asarray(rows, dtype=float)
        constraints = LinearConstraint(A, lb, ub)
        integrality = np.ones(n_vars, dtype=int)
        bounds = Bounds(lb=np.zeros(n_vars), ub=np.full(n_vars, 500.0))

        res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)
        if not res.success or res.x is None:
            continue

        for k, val in enumerate(res.x):
            qty = round(float(val))
            if qty <= 0:
                continue
            d_idx, r_idx, cost = pairs[k]
            d_id = donors[d_idx][0]
            r_id, _, reason = recipients[r_idx]
            best_batch = fac_batches[d_id][0]  # FEFO earliest valid batch
            recommendations.append(
                TransferRecommendation(
                    id=f"TRF-{uuid.uuid4().hex[:6].upper()}",
                    from_facility_id=d_id,
                    from_facility_name=facilities[d_id].name,
                    to_facility_id=r_id,
                    to_facility_name=facilities[r_id].name,
                    item_id=item_id,
                    item_name=item_name,
                    batch_id=best_batch.batch_id,
                    quantity=qty,
                    estimated_cost=round(qty * cost, 2),
                    cold_chain_verified=(not cold_required) or (
                        facilities[d_id].cold_chain_capable and facilities[r_id].cold_chain_capable
                    ),
                    fefo_expiry_days=best_batch.expiry_days,
                    urgency_reason=reason,
                    status=TransferStatus.RECOMMENDED,
                )
            )

    return recommendations
