"""Surge-aware ambulance & hospital matching engine (MediLink + MediStock bridge)."""

from __future__ import annotations

import math

from ..models import (
    AmbulanceUnit,
    EmergencyRequestCreate,
    EmergencySeverity,
    Facility,
    MedicineBatch,
)


def match_best_hospital_and_ambulance(
    request: EmergencyRequestCreate,
    facilities: dict[str, Facility],
    batches: list[MedicineBatch],
    ambulances: list[AmbulanceUnit],
) -> tuple[Facility, AmbulanceUnit, int, float, str]:
    """Select the optimal hospital with BOTH open beds AND verified medicine/blood stock."""
    best_fac: Facility | None = None
    best_score = -1e9
    best_reason = ""

    for fac in facilities.values():
        dist = math.hypot(fac.x - request.origin_x, fac.y - request.origin_y)
        beds_needed_pool = (
            fac.icu_beds_available
            if request.severity == EmergencySeverity.CRITICAL
            else fac.er_beds_available
        )
        stock_qty = sum(
            b.quantity
            for b in batches
            if b.facility_id == fac.id and b.item_id == request.required_item_id and b.expiry_days > 0
        )

        # Penalize hospitals without beds or without required critical stock
        bed_score = min(beds_needed_pool, 8) * 12.0 if beds_needed_pool > 0 else -120.0
        stock_score = (
            min(stock_qty, 40) * 1.5
            if stock_qty >= request.required_units
            else -140.0
        )
        distance_penalty = dist * 0.85
        surge_penalty = (fac.surge_multiplier - 1.0) * 15.0

        score = bed_score + stock_score - distance_penalty - surge_penalty
        if score > best_score:
            best_score = score
            best_fac = fac
            best_reason = (
                f"{beds_needed_pool} {'ICU' if request.severity == EmergencySeverity.CRITICAL else 'ER'} beds free, "
                f"{stock_qty} units of {request.required_item_id} verified, "
                f"{round(dist, 1)} km away"
            )

    assert best_fac is not None

    # Pick closest idle ambulance, or fallback to least-busy unit
    idle_units = [a for a in ambulances if a.status == "idle"]
    pool = idle_units if idle_units else ambulances
    best_amb = min(
        pool,
        key=lambda a: math.hypot(a.x - request.origin_x, a.y - request.origin_y),
    )
    eta_minutes = max(
        4,
        round((math.hypot(best_amb.x - request.origin_x, best_amb.y - request.origin_y) + math.hypot(best_fac.x - request.origin_x, best_fac.y - request.origin_y)) * 0.38),
    )
    return best_fac, best_amb, eta_minutes, round(best_score, 1), best_reason
