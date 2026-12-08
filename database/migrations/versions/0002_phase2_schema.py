"""Phase 2 normalized healthcare & inventory schema.

Revision ID: 0002_phase2_schema
Revises: 0001_initial_schema
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_phase2_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Drop Phase 1 starter tables cleanly so Phase 2 constraints & indexes apply uniformly
    for tbl in ("audit_events", "inventory_batches", "patients", "hospitals"):
        op.drop_table(tbl)

    from database.models import Base

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in (
        "audit_events",
        "transfer_requests",
        "stock_movements",
        "inventory_batches",
        "medicines",
        "blood_requests",
        "blood_inventory",
        "emergencies",
        "ambulances",
        "appointments",
        "patients",
        "hospitals",
        "revoked_tokens",
        "users",
    ):
        op.drop_table(tbl)
    _ = sa
