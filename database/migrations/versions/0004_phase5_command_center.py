"""Phase 5 reservations and idempotent approval records.

Revision ID: 0004_phase5_command_center
Revises: 0003_phase4_ai_logs
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_phase5_command_center"
down_revision = "0003_phase4_ai_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = [c["name"] for c in insp.get_columns("inventory_batches")]
    if "reserved_quantity" not in cols:
        op.add_column(
            "inventory_batches",
            sa.Column("reserved_quantity", sa.Integer(), nullable=False, server_default="0"),
        )
    from database.models import Base

    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    op.drop_table("approval_records")
