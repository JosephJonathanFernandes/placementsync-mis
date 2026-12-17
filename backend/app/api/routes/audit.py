"""Audit log API routes (Phase 5 + Phase 7 auth + Phase 23 integrity)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.schemas.audit_log import AuditLogOut
from app.services.audit_chain import verify_audit_chain

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get(
    "",
    response_model=list[AuditLogOut],
    summary="List audit log entries (auth required)",
)
def list_audit_logs(
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = Query(default=100, ge=1, le=500),
    table_name: str | None = Query(None),
    action: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    """Return audit log entries, optionally filtered by table or action."""
    query = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if table_name:
        query = query.filter(AuditLog.table_name == table_name)
    if action:
        query = query.filter(AuditLog.action == action)
    logs = query.offset(skip).limit(limit).all()
    return [AuditLogOut.model_validate(l) for l in logs]


@router.get(
    "/summary",
    summary="Audit log summary counts (auth required)",
)
def audit_summary(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return counts of audit actions by table."""
    rows = (
        db.query(AuditLog.table_name, AuditLog.action, func.count(AuditLog.id))
        .group_by(AuditLog.table_name, AuditLog.action)
        .all()
    )
    summary: dict[str, dict[str, int]] = {}
    for table, action, count in rows:
        summary.setdefault(table, {})[action] = int(count)
    logger.info("Audit summary requested by user %s", current_user.username)
    return summary


@router.get(
    "/verify",
    summary="Verify the audit hash chain (auth required)",
)
def verify_audit_integrity(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Recompute the chain and report the first entry that does not match.

    A valid result means no audit row was edited, inserted or reordered after
    it was written. Truncating the newest rows is not detectable without an
    external anchor, which is documented rather than hidden.
    """
    result = verify_audit_chain(db)
    logger.info(
        "Audit chain verification by %s: %s",
        current_user.username,
        "valid"
        if result["valid"]
        else f"broken at entry {result['first_invalid_id']}",
    )
    return result
