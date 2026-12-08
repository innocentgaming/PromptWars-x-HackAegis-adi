"""Connected Emergency Response & Resource Intelligence Command Center Service (Phase 5)."""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from database.models import (
    AmbulanceModel,
    ApprovalRecordModel,
    AuditEventModel,
    BloodRequestModel,
    EmergencyRequestModel,
    HospitalModel,
    InventoryBatchModel,
    TransferRequestModel,
)

_RESERVE_LOCK = threading.RLock()
STALE_THRESHOLD_SECONDS = 900  # 15 minutes
logger = logging.getLogger("medigrid.command_center")


def compute_freshness(hospital: HospitalModel, now: datetime | None = None) -> str:
    """Classify hospital readiness freshness as CONFIRMED, REPORTED, STALE, or UNKNOWN."""
    src = (hospital.availability_source or "").lower()
    if src == "unknown" or not hospital.last_updated_at:
        return "UNKNOWN"
    try:
        updated = datetime.fromisoformat(hospital.last_updated_at.replace("Z", "+00:00"))
        ref = now or datetime.now(UTC)
        age = (ref - updated).total_seconds()
        if age > STALE_THRESHOLD_SECONDS:
            return "STALE"
    except ValueError:
        return "UNKNOWN"
    return "CONFIRMED" if src == "verified" else "REPORTED"


def compute_usable_stock(db: Session, facility_id: str, item_id: str) -> dict[str, int]:
    """Calculate usable stock = valid non-expired inventory - active reservations."""
    today = datetime.now(UTC).date().isoformat()
    batches = list(
        db.query(InventoryBatchModel)
        .filter(
            InventoryBatchModel.facility_id == facility_id,
            InventoryBatchModel.item_id == item_id,
            InventoryBatchModel.expiry_date >= today,
        )
        .order_by(InventoryBatchModel.expiry_date.asc(), InventoryBatchModel.batch_id.asc())
        .all()
    )
    valid_stock = sum(b.quantity for b in batches)
    reserved_units = sum(b.reserved_quantity for b in batches)
    return {
        "valid_stock": valid_stock,
        "reserved_units": reserved_units,
        "usable_stock": max(0, valid_stock - reserved_units),
    }


def reserve_fefo_stock(db: Session, *, facility_id: str, item_id: str, units: int) -> list[dict[str, object]]:
    """Reserve stock across non-expired FEFO batches atomically."""
    if units <= 0:
        raise ValueError("Reservation units must be positive.")
    today = datetime.now(UTC).date().isoformat()
    with _RESERVE_LOCK:
        batches = list(
            db.query(InventoryBatchModel)
            .filter(
                InventoryBatchModel.facility_id == facility_id,
                InventoryBatchModel.item_id == item_id,
                InventoryBatchModel.expiry_date >= today,
            )
            .order_by(InventoryBatchModel.expiry_date.asc(), InventoryBatchModel.batch_id.asc())
            .all()
        )
        usable = sum(max(0, b.quantity - b.reserved_quantity) for b in batches)
        if usable < units:
            raise ValueError(f"Insufficient usable FEFO stock: requested {units}, usable {usable}.")
        remaining = units
        reserved_batches: list[dict[str, object]] = []
        for b in batches:
            if remaining <= 0:
                break
            avail = max(0, b.quantity - b.reserved_quantity)
            if avail <= 0:
                continue
            take = min(avail, remaining)
            b.reserved_quantity += take
            remaining -= take
            reserved_batches.append({"batch_id": b.batch_id, "reserved": take})
        db.commit()
        return reserved_batches


def get_command_center_snapshot(db: Session, ai_svc) -> dict[str, object]:
    """Aggregate live emergencies, hospital readiness, inventory availability, AI forecasts/MILP, approvals, and audit."""
    now = datetime.now(UTC)
    hospitals = list(db.query(HospitalModel).order_by(HospitalModel.name.asc()).all())
    emergencies = list(db.query(EmergencyRequestModel).order_by(EmergencyRequestModel.created_at.desc()).all())
    ambulances = list(db.query(AmbulanceModel).order_by(AmbulanceModel.callsign.asc()).all())
    transfers = list(db.query(TransferRequestModel).order_by(TransferRequestModel.created_at.desc()).all())
    blood_reqs = list(db.query(BloodRequestModel).order_by(BloodRequestModel.created_at.desc()).all())
    approvals = list(db.query(ApprovalRecordModel).order_by(ApprovalRecordModel.created_at.desc()).limit(25).all())
    audits = list(db.query(AuditEventModel).order_by(AuditEventModel.timestamp.desc()).limit(25).all())

    # Graceful AI integration: never block emergency workflows if AI fails
    ai_status = "available"
    ai_error: str | None = None
    forecasts: list[dict[str, object]] = []
    recommendations: list[dict[str, object]] = []
    try:
        forecasts = ai_svc.run_forecasts(db, horizon_days=7, persist=False)
        opt_res = ai_svc.run_optimizations(db, persist=False, forecasts=forecasts)
        recommendations = list(opt_res.get("recommendations", []))
    except Exception as exc:
        logger.warning("AI intelligence degraded in command center: %s", exc)
        ai_status = "unavailable"
        ai_error = "AI forecasting/optimization temporarily unavailable; core emergency workflows active."

    # Batch-load valid INSULIN batches in a single query to avoid N+1 per hospital
    today_str = now.date().isoformat()
    insulin_batches = list(
        db.query(InventoryBatchModel)
        .filter(InventoryBatchModel.item_id == "INSULIN", InventoryBatchModel.expiry_date >= today_str)
        .all()
    )
    ins_by_fac: dict[str, tuple[int, int]] = {}
    for b in insulin_batches:
        v_prev, r_prev = ins_by_fac.get(b.facility_id, (0, 0))
        ins_by_fac[b.facility_id] = (v_prev + b.quantity, r_prev + b.reserved_quantity)

    readiness = []
    for h in hospitals:
        freshness = compute_freshness(h, now=now)
        v_qty, r_qty = ins_by_fac.get(h.id, (0, 0))
        readiness.append(
            {
                "hospital_id": h.id,
                "hospital_name": h.name,
                "city_zone": h.city_zone,
                "icu_beds_available": h.icu_beds_available,
                "icu_beds_total": h.icu_beds_total,
                "er_beds_available": h.er_beds_available,
                "er_beds_total": h.er_beds_total,
                "usable_insulin_stock": max(0, v_qty - r_qty),
                "reserved_insulin_units": r_qty,
                "freshness": freshness,
                "data_source": h.availability_source,
                "last_updated_at": h.last_updated_at,
            }
        )

    return {
        "generated_at": now.isoformat(),
        "ai_status": ai_status,
        "ai_error": ai_error,
        "emergencies": [
            {
                "id": e.id,
                "patient_alias": e.patient_alias,
                "condition": e.condition,
                "severity": e.severity,
                "required_item_id": e.required_item_id,
                "required_units": e.required_units,
                "assigned_facility_id": e.assigned_facility_id,
                "facility_availability_source": e.facility_availability_source,
                "ambulance_id": e.ambulance_id,
                "status": e.status,
                "created_at": e.created_at,
            }
            for e in emergencies
        ],
        "hospital_readiness": readiness,
        "ambulances": [
            {
                "id": a.id,
                "callsign": a.callsign,
                "status": a.status,
                "trip_status": a.trip_status,
                "assigned_emergency_id": a.assigned_emergency_id,
                "target_facility_id": a.target_facility_id,
            }
            for a in ambulances
        ],
        "forecasts": forecasts,
        "recommendations": recommendations,
        "pending_transfers": [
            {"id": t.id, "from": t.from_facility_id, "to": t.to_facility_id, "item_id": t.item_id, "quantity": t.quantity, "status": t.status}
            for t in transfers
            if t.status == "pending"
        ],
        "pending_blood_requests": [
            {"id": b.id, "facility_id": b.facility_id, "blood_group": b.blood_group, "units": b.units, "status": b.status}
            for b in blood_reqs
            if b.status == "pending_verification"
        ],
        "approvals": [
            {
                "id": ap.id,
                "target_type": ap.target_type,
                "target_id": ap.target_id,
                "decision": ap.decision,
                "reason": ap.reason,
                "actor_role": ap.actor_role,
                "created_at": ap.created_at,
            }
            for ap in approvals
        ],
        "audit_timeline": [
            {
                "id": au.id,
                "timestamp": au.timestamp,
                "actor_role": au.actor_role,
                "action": au.action,
                "target_resource": au.target_resource,
            }
            for au in audits
        ],
    }


def record_idempotent_approval(
    db: Session,
    *,
    target_type: str,
    target_id: str,
    decision: str,
    reason: str,
    idempotency_key: str,
    actor_id: str,
    actor_role: str,
    actor_name: str,
    healthcare_svc,
    inventory_svc,
) -> tuple[ApprovalRecordModel, bool]:
    """Execute an authorized approval/rejection with idempotency protection."""
    existing = (
        db.query(ApprovalRecordModel)
        .filter(ApprovalRecordModel.idempotency_key == idempotency_key)
        .first()
    )
    if existing is not None:
        return existing, True

    if target_type == "emergency":
        target_state = "APPROVED" if decision == "approve" else "REJECTED"
        em = healthcare_svc.transition_emergency_state(
            db, emergency_id=target_id, target_state=target_state, actor_name=actor_name, note=reason
        )
        if em is None:
            raise LookupError("Emergency not found.")
    elif target_type == "ambulance":
        if decision == "approve":
            amb = healthcare_svc.ambulance_assignment_step(db, ambulance_id=target_id, step="approve")
            if amb is None:
                raise LookupError("Ambulance not found.")
    elif target_type == "medicine_transfer":
        trf = inventory_svc.decide_transfer_request(
            db, transfer_id=target_id, decision=decision, approved_by=actor_id, note=reason
        )
        if trf is None:
            raise LookupError("Transfer request not found.")
    elif target_type == "blood_transfer":
        if decision == "approve":
            blr = healthcare_svc.approve_blood_request(
                db, request_id=target_id, approved_by=actor_name, compatibility_verified=True
            )
            if blr is None:
                raise LookupError("Blood request not found.")
    else:
        raise ValueError(f"Unsupported approval target_type '{target_type}'.")

    rec = ApprovalRecordModel(
        id=f"APR-{uuid.uuid4().hex[:6].upper()}",
        target_type=target_type,
        target_id=target_id,
        decision=decision,
        reason=reason[:240],
        idempotency_key=idempotency_key,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_name=actor_name,
        created_at=datetime.now(UTC).isoformat(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec, False
