"""Phase 6 agent execution logs and simulation runs.

Revision ID: 0005_phase6_agents_and_twin
Revises: 0004_phase5_command_center
Create Date: 2026-12-08
"""

from __future__ import annotations

from alembic import op

revision = "0005_phase6_agents_and_twin"
down_revision = "0004_phase5_command_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    from database.models import Base

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in ("simulation_runs", "agent_execution_logs"):
        op.drop_table(tbl)
