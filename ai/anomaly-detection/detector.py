"""IsolationForest Anomaly Detection for consumption, stock changes, wastage, and expiry."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
from sklearn.ensemble import IsolationForest

from database.models import InventoryBatchModel, StockMovementModel

DISCLAIMER = "Investigation signal only — an anomaly does not automatically imply misconduct."


def detect_anomalies(
    batches: list[InventoryBatchModel],
    movements: list[StockMovementModel],
    forecasts: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Detect consumption, stock-delta, wastage, and expiry anomalies."""
    now = datetime.now(UTC)
    today = now.date().isoformat()
    near_expiry_cutoff = (now.date() + timedelta(days=14)).isoformat()

    # Aggregate batch stats per (facility_id, item_id)
    grouped: dict[tuple[str, str], list[InventoryBatchModel]] = {}
    for b in batches:
        grouped.setdefault((b.facility_id, b.item_id), []).append(b)

    # Aggregate recent movement volatility per (facility_id, item_id)
    deltas: dict[tuple[str, str], list[int]] = {}
    for m in movements:
        deltas.setdefault((m.facility_id, m.item_id), []).append(abs(m.quantity_delta))

    fc_map = {(str(f["facility_id"]), str(f["item_id"])): f for f in forecasts}

    keys: list[tuple[str, str]] = []
    feature_rows: list[list[float]] = []
    feature_dicts: list[dict[str, float]] = []

    for key, grp in grouped.items():
        total_qty = sum(b.quantity for b in grp)
        expired_qty = sum(b.quantity for b in grp if b.expiry_date < today)
        near_exp_qty = sum(b.quantity for b in grp if today <= b.expiry_date <= near_expiry_cutoff)
        expired_ratio = expired_qty / max(1, total_qty)
        near_exp_ratio = near_exp_qty / max(1, total_qty)

        fc = fc_map.get(key)
        burn = float(fc["predicted_daily_burn"]) if fc else 2.0
        burn_to_stock = burn / max(1.0, float(total_qty))
        max_delta = float(max(deltas.get(key, [0])))

        vec = [burn_to_stock, expired_ratio, near_exp_ratio, max_delta]
        keys.append(key)
        feature_rows.append(vec)
        feature_dicts.append(
            {
                "burn_to_stock_ratio": round(burn_to_stock, 3),
                "expired_stock_ratio": round(expired_ratio, 3),
                "near_expiry_ratio": round(near_exp_ratio, 3),
                "max_stock_delta": round(max_delta, 1),
            }
        )

    if not feature_rows:
        return []

    anomalies: list[dict[str, object]] = []
    scores = np.zeros(len(feature_rows), dtype=float)
    iso_flags = np.ones(len(feature_rows), dtype=int)
    if len(feature_rows) >= 3:
        iso = IsolationForest(contamination=0.2, random_state=42)
        arr = np.asarray(feature_rows, dtype=float)
        iso_flags = iso.fit_predict(arr)
        scores = -iso.decision_function(arr)

    for idx, (fac_id, item_id) in enumerate(keys):
        feats = feature_dicts[idx]
        reasons: list[str] = []
        if feats["expired_stock_ratio"] > 0.0:
            reasons.append(f"expired stock ratio {feats['expired_stock_ratio']:.0%}")
        if feats["near_expiry_ratio"] >= 0.4:
            reasons.append(f"high near-expiry share {feats['near_expiry_ratio']:.0%}")
        if feats["burn_to_stock_ratio"] >= 0.35:
            reasons.append(f"elevated burn/stock ratio {feats['burn_to_stock_ratio']:.2f}")
        if feats["max_stock_delta"] >= 25.0:
            reasons.append(f"large stock delta ({feats['max_stock_delta']:.0f}u)")

        is_flagged = bool(iso_flags[idx] == -1) or len(reasons) > 0
        if not is_flagged:
            continue

        anomalies.append(
            {
                "id": f"ANM-{uuid.uuid4().hex[:6].upper()}",
                "facility_id": fac_id,
                "item_id": item_id,
                "anomaly_score": round(max(0.05, float(scores[idx])), 3),
                "relevant_features": feats,
                "explanation": "; ".join(reasons) if reasons else "Multivariate IsolationForest outlier.",
                "investigation_status": "open",
                "disclaimer": DISCLAIMER,
                "detected_at": now.isoformat(),
            }
        )

    return anomalies
