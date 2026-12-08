"""Inventory Intelligence Service — FEFO Batches & Stock Tracking."""

from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import InventoryBatchModel


def list_batches_fefo(db: Session) -> list[InventoryBatchModel]:
    """Return inventory batches ordered by First-Expiry-First-Out (earliest expiry first)."""
    return list(
        db.query(InventoryBatchModel).order_by(InventoryBatchModel.expiry_days.asc()).all()
    )
