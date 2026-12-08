"""Initial unified MediGrid AI schema.

Revision ID: 0001_initial_schema
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hospitals",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("city_zone", sa.String(64), nullable=False),
        sa.Column("contact_phone", sa.String(32), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("icu_beds_total", sa.Integer(), nullable=False),
        sa.Column("icu_beds_available", sa.Integer(), nullable=False),
        sa.Column("er_beds_total", sa.Integer(), nullable=False),
        sa.Column("er_beds_available", sa.Integer(), nullable=False),
        sa.Column("cold_chain_capable", sa.Boolean(), nullable=False),
        sa.Column("availability_source", sa.String(24), nullable=False),
        sa.Column("last_updated_at", sa.String(48), nullable=False),
    )
    op.create_table(
        "patients",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("alias", sa.String(80), nullable=False),
        sa.Column("age_group", sa.String(40), nullable=False),
        sa.Column("blood_group", sa.String(8), nullable=False),
        sa.Column("assigned_facility_id", sa.String(32), sa.ForeignKey("hospitals.id"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("created_at", sa.String(48), nullable=False),
    )
    op.create_table(
        "inventory_batches",
        sa.Column("batch_id", sa.String(40), primary_key=True),
        sa.Column("facility_id", sa.String(32), sa.ForeignKey("hospitals.id"), nullable=False),
        sa.Column("item_id", sa.String(40), nullable=False),
        sa.Column("item_name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(24), nullable=False),
        sa.Column("supplier", sa.String(80), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("safety_stock", sa.Integer(), nullable=False),
        sa.Column("expiry_days", sa.Integer(), nullable=False),
        sa.Column("cold_chain_required", sa.Boolean(), nullable=False),
        sa.Column("unit_cost", sa.Float(), nullable=False),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("timestamp", sa.String(48), nullable=False),
        sa.Column("actor_role", sa.String(40), nullable=False),
        sa.Column("actor_name", sa.String(80), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("inventory_batches")
    op.drop_table("patients")
    op.drop_table("hospitals")
