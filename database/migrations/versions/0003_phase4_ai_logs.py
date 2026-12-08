"""Phase 4 AI prediction logs, anomaly records, and optimization records.

Revision ID: 0003_phase4_ai_logs
Revises: 0002_phase2_schema
Create Date: 2026-12-08
"""

from __future__ import annotations

from alembic import op

revision = "0003_phase4_ai_logs"
down_revision = "0002_phase2_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    from database.models import Base

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in ("optimization_records", "anomaly_records", "prediction_logs"):
        op.drop_table(tbl)
