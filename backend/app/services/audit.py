# -*- coding: utf-8 -*-
"""Audit logging helper."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog


def log_audit(
    db: Session,
    *,
    action: str,
    object_type: str,
    object_id: int | None = None,
    payload: dict | None = None,
    actor_id: int | None = None,
    ip: str | None = None,
) -> AuditLog:
    """Add an audit entry to the session (caller commits)."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        payload=payload,
        ip=ip,
    )
    db.add(entry)
    return entry
