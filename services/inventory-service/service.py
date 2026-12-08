"""Inventory Intelligence Service — Medicine Catalogue, Batches, Stock Ops, and Transaction-Safe FEFO."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from database.models import (
    HospitalModel,
    InventoryBatchModel,
    MedicineModel,
    StockMovementModel,
    TransferRequestModel,
)

_STOCK_LOCK = threading.RLock()


class InsufficientStockError(Exception):
    """Raised when non-expired FEFO stock cannot fulfill requested quantity."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _today_str() -> str:
    return datetime.now(UTC).date().isoformat()


def _record_movement(
    db: Session,
    *,
    facility_id: str,
    item_id: str,
    batch_id: str,
    movement_type: str,
    quantity_delta: int,
    actor_id: str,
    note: str,
) -> StockMovementModel:
    mv = StockMovementModel(
        id=f"MOV-{uuid.uuid4().hex[:6].upper()}",
        facility_id=facility_id,
        item_id=item_id,
        batch_id=batch_id,
        movement_type=movement_type,
        quantity_delta=quantity_delta,
        actor_id=actor_id,
        note=note[:240],
        created_at=_now(),
    )
    db.add(mv)
    return mv


# --- Medicine Catalogue ---
def create_medicine(db: Session, data: dict[str, object]) -> MedicineModel:
    if db.get(MedicineModel, str(data["item_id"])) is not None:
        raise ValueError(f"Medicine '{data['item_id']}' already exists.")
    med = MedicineModel(
        item_id=str(data["item_id"]),
        item_name=str(data["item_name"]),
        category=str(data.get("category", "medicine")),
        unit=str(data.get("unit", "vials")),
        supplier=str(data.get("supplier", "Verified Supplier")),
        storage_requirement=str(data.get("storage_requirement", "Room Temp (15-25C)")),
        cold_chain_required=bool(data.get("cold_chain_required", False)),
        unit_cost=float(data.get("unit_cost", 10.0)),  # type: ignore[arg-type]
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    return med


def list_medicines(db: Session) -> list[MedicineModel]:
    return list(db.query(MedicineModel).order_by(MedicineModel.item_name.asc()).all())


# --- Inventory Batches & FEFO ---
def list_batches_fefo(
    db: Session, *, facility_id: str = "", item_id: str = "", include_expired: bool = True
) -> list[InventoryBatchModel]:
    q = db.query(InventoryBatchModel)
    if facility_id:
        q = q.filter(InventoryBatchModel.facility_id == facility_id)
    if item_id:
        q = q.filter(InventoryBatchModel.item_id == item_id)
    if not include_expired:
        q = q.filter(InventoryBatchModel.expiry_date >= _today_str())
    return list(
        q.order_by(InventoryBatchModel.expiry_date.asc(), InventoryBatchModel.batch_id.asc()).all()
    )


def add_batch(db: Session, data: dict[str, object], actor_id: str) -> InventoryBatchModel:
    if db.get(HospitalModel, str(data["facility_id"])) is None:
        raise LookupError("Hospital not found.")
    if db.get(MedicineModel, str(data["item_id"])) is None:
        raise LookupError("Medicine not found in catalogue.")
    if db.get(InventoryBatchModel, str(data["batch_id"])) is not None:
        raise ValueError(f"Batch '{data['batch_id']}' already exists.")

    with _STOCK_LOCK:
        batch = InventoryBatchModel(
            batch_id=str(data["batch_id"]),
            facility_id=str(data["facility_id"]),
            item_id=str(data["item_id"]),
            quantity=int(data["quantity"]),  # type: ignore[arg-type]
            safety_stock=int(data.get("safety_stock", 10)),  # type: ignore[arg-type]
            expiry_date=str(data["expiry_date"]),
            supplier=str(data.get("supplier", "Verified Supplier")),
            storage_conditions=str(data.get("storage_conditions", "Standard")),
        )
        db.add(batch)
        db.flush()
        _record_movement(
            db,
            facility_id=batch.facility_id,
            item_id=batch.item_id,
            batch_id=batch.batch_id,
            movement_type="stock_in",
            quantity_delta=batch.quantity,
            actor_id=actor_id,
            note="Initial batch stock-in",
        )
        db.commit()
        db.refresh(batch)
        return batch


def stock_in(
    db: Session, *, batch_id: str, units: int, actor_id: str, note: str = "Stock-in"
) -> InventoryBatchModel:
    if units <= 0:
        raise ValueError("Stock-in units must be positive.")
    with _STOCK_LOCK:
        batch = db.get(InventoryBatchModel, batch_id)
        if batch is None:
            raise LookupError("Batch not found.")
        batch.quantity += units
        _record_movement(
            db,
            facility_id=batch.facility_id,
            item_id=batch.item_id,
            batch_id=batch.batch_id,
            movement_type="stock_in",
            quantity_delta=units,
            actor_id=actor_id,
            note=note,
        )
        db.commit()
        db.refresh(batch)
        return batch


def adjust_stock(
    db: Session, *, batch_id: str, new_quantity: int, actor_id: str, note: str = "Inventory adjustment"
) -> InventoryBatchModel:
    if new_quantity < 0:
        raise ValueError("Adjusted quantity cannot be negative.")
    with _STOCK_LOCK:
        batch = db.get(InventoryBatchModel, batch_id)
        if batch is None:
            raise LookupError("Batch not found.")
        delta = new_quantity - batch.quantity
        batch.quantity = new_quantity
        _record_movement(
            db,
            facility_id=batch.facility_id,
            item_id=batch.item_id,
            batch_id=batch.batch_id,
            movement_type="adjustment",
            quantity_delta=delta,
            actor_id=actor_id,
            note=note,
        )
        db.commit()
        db.refresh(batch)
        return batch


def consume_fefo(
    db: Session,
    *,
    facility_id: str,
    item_id: str,
    units: int,
    actor_id: str,
    note: str = "FEFO stock-out",
    reference_date: str | None = None,
) -> list[dict[str, object]]:
    """
    Transaction-safe First-Expiry-First-Out (FEFO) consumption.
    - Excludes expired batches (expiry_date < reference_date).
    - Orders deterministically by (expiry_date ASC, batch_id ASC).
    - Supports partial consumption across multiple batches.
    - Rolls back atomically if total valid quantity < requested units.
    """
    if units <= 0:
        raise ValueError("Requested consumption units must be positive.")

    today = reference_date or _today_str()
    with _STOCK_LOCK:
        candidates = list(
            db.query(InventoryBatchModel)
            .filter(
                InventoryBatchModel.facility_id == facility_id,
                InventoryBatchModel.item_id == item_id,
                InventoryBatchModel.quantity > 0,
                InventoryBatchModel.expiry_date >= today,
            )
            .order_by(InventoryBatchModel.expiry_date.asc(), InventoryBatchModel.batch_id.asc())
            .all()
        )
        total_available = sum(b.quantity for b in candidates)
        if total_available < units:
            raise InsufficientStockError(
                f"Insufficient non-expired FEFO stock for {item_id} at {facility_id}: "
                f"requested {units}, available {total_available}."
            )

        remaining = units
        allocations: list[dict[str, object]] = []
        for batch in candidates:
            if remaining <= 0:
                break
            take = min(batch.quantity, remaining)
            batch.quantity -= take
            remaining -= take
            _record_movement(
                db,
                facility_id=facility_id,
                item_id=item_id,
                batch_id=batch.batch_id,
                movement_type="stock_out",
                quantity_delta=-take,
                actor_id=actor_id,
                note=note,
            )
            allocations.append(
                {
                    "batch_id": batch.batch_id,
                    "expiry_date": batch.expiry_date,
                    "units_consumed": take,
                    "remaining_in_batch": batch.quantity,
                }
            )
        db.commit()
        return allocations


# --- Transfer Requests & Approvals ---
def create_transfer_request(
    db: Session,
    *,
    from_facility_id: str,
    to_facility_id: str,
    item_id: str,
    batch_id: str,
    quantity: int,
    requested_by: str,
    note: str = "",
) -> TransferRequestModel:
    if from_facility_id == to_facility_id:
        raise ValueError("Source and destination hospitals must differ.")
    batch = db.get(InventoryBatchModel, batch_id)
    if batch is None or batch.facility_id != from_facility_id or batch.item_id != item_id:
        raise LookupError("Source batch not found at donor facility.")
    if db.get(HospitalModel, to_facility_id) is None:
        raise LookupError("Destination hospital not found.")
    if batch.quantity < quantity:
        raise InsufficientStockError("Donor batch has insufficient units for transfer.")

    now = _now()
    trf = TransferRequestModel(
        id=f"TRF-{uuid.uuid4().hex[:6].upper()}",
        from_facility_id=from_facility_id,
        to_facility_id=to_facility_id,
        item_id=item_id,
        batch_id=batch_id,
        quantity=quantity,
        status="pending",
        requested_by=requested_by,
        note=note,
        created_at=now,
        updated_at=now,
    )
    db.add(trf)
    db.commit()
    db.refresh(trf)
    return trf


def decide_transfer_request(
    db: Session, *, transfer_id: str, decision: str, approved_by: str, note: str = ""
) -> TransferRequestModel | None:
    with _STOCK_LOCK:
        trf = db.get(TransferRequestModel, transfer_id)
        if trf is None:
            return None
        if trf.status != "pending":
            raise ValueError(f"Transfer '{transfer_id}' already decided ({trf.status}).")

        now = _now()
        if decision == "approve":
            donor_batch = db.get(InventoryBatchModel, trf.batch_id)
            if donor_batch is None or donor_batch.quantity < trf.quantity:
                raise InsufficientStockError("Donor batch no longer has sufficient stock.")
            donor_batch.quantity -= trf.quantity
            _record_movement(
                db,
                facility_id=trf.from_facility_id,
                item_id=trf.item_id,
                batch_id=donor_batch.batch_id,
                movement_type="transfer_out",
                quantity_delta=-trf.quantity,
                actor_id=approved_by,
                note=f"Transfer {trf.id} to {trf.to_facility_id}",
            )

            dest_batch_id = f"{donor_batch.batch_id}-TO-{trf.to_facility_id[-3:]}"
            dest_batch = db.get(InventoryBatchModel, dest_batch_id)
            if dest_batch is None:
                dest_batch = InventoryBatchModel(
                    batch_id=dest_batch_id,
                    facility_id=trf.to_facility_id,
                    item_id=trf.item_id,
                    quantity=trf.quantity,
                    safety_stock=donor_batch.safety_stock,
                    expiry_date=donor_batch.expiry_date,
                    supplier=donor_batch.supplier,
                    storage_conditions=donor_batch.storage_conditions,
                )
                db.add(dest_batch)
                db.flush()
            else:
                dest_batch.quantity += trf.quantity

            _record_movement(
                db,
                facility_id=trf.to_facility_id,
                item_id=trf.item_id,
                batch_id=dest_batch.batch_id,
                movement_type="transfer_in",
                quantity_delta=trf.quantity,
                actor_id=approved_by,
                note=f"Transfer {trf.id} from {trf.from_facility_id}",
            )
            trf.status = "approved"
        elif decision == "reject":
            trf.status = "rejected"
        else:
            raise ValueError("Decision must be 'approve' or 'reject'.")

        trf.approved_by = approved_by
        trf.note = note or trf.note
        trf.updated_at = now
        db.commit()
        db.refresh(trf)
        return trf


def list_transfers(db: Session) -> list[TransferRequestModel]:
    return list(db.query(TransferRequestModel).order_by(TransferRequestModel.created_at.desc()).all())


def list_movements(db: Session, facility_id: str = "", limit: int = 50) -> list[StockMovementModel]:
    q = db.query(StockMovementModel)
    if facility_id:
        q = q.filter(StockMovementModel.facility_id == facility_id)
    return list(q.order_by(StockMovementModel.created_at.desc()).limit(min(limit, 200)).all())
