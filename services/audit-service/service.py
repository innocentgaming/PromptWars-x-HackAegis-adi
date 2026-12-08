"""Audit Logging Service — records sensitive actions without leaking secrets."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from database.models import AuditEventModel


def record_audit_event(
    db: Session,
    *,
    actor_id: str,
    actor_role: str,
    actor_name: str,
    action: str,
    target_resource: str,
    request_id: str,
    result: str,
    approval_info: str = "",
) -> AuditEventModel:
    """Append an immutable audit log entry for a sensitive operation."""
    entry = AuditEventModel(
        id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.now(UTC).isoformat(),
        actor_id=actor_id,
        actor_role=actor_role,
        actor_name=actor_name,
        action=action,
        target_resource=target_resource,
        request_id=request_id,
        result=result,
        approval_info=approval_info[:240],
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_audit_events(db: Session, limit: int = 50) -> list[AuditEventModel]:
    """Return most recent audit events."""
    return list(
        db.query(AuditEventModel)
        .order_by(AuditEventModel.timestamp.desc())
        .limit(min(limit, 200))
        .all()
    )
