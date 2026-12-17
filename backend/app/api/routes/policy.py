"""Offer policy routes (Phase 24).

Endpoints:
    GET /api/policy        - Current one-offer / dream-offer policy
    PUT /api/policy        - Update the policy (placement officer only, audited)
    GET /api/policy/check  - Preview how the policy treats a candidate offer
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.models.student import Student
from app.schemas.offer import PlacementPolicyOut, PlacementPolicyUpdate
from app.services.offer_policy import (
    evaluate_offer,
    get_or_create_policy,
    policy_payload,
)

router = APIRouter(prefix="/api/policy", tags=["policy"])


@router.get(
    "",
    response_model=PlacementPolicyOut,
    summary="Get the current offer policy (auth required)",
)
def get_policy(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> PlacementPolicyOut:
    policy = get_or_create_policy(db)
    db.commit()
    db.refresh(policy)
    return PlacementPolicyOut(**policy_payload(policy))


@router.put(
    "",
    response_model=PlacementPolicyOut,
    summary="Update the one-offer / dream-offer policy (placement officer only)",
)
def update_policy(
    current_user: PlacementOfficerUser,
    payload: PlacementPolicyUpdate,
    db: Session = Depends(get_db),
) -> PlacementPolicyOut:
    policy = get_or_create_policy(db)
    changes = payload.model_dump(exclude_unset=True)

    if "one_offer_policy" in changes and changes["one_offer_policy"] is None:
        raise HTTPException(status_code=422, detail="one_offer_policy cannot be null")
    if "policy_note" in changes and isinstance(changes["policy_note"], str):
        changes["policy_note"] = changes["policy_note"].strip() or None

    old_values = {field: getattr(policy, field) for field in changes}
    for field, value in changes.items():
        setattr(policy, field, value)
    policy.updated_by = current_user.username

    db.add(
        AuditLog(
            table_name="placement_policies",
            record_id=policy.id,
            action="update",
            old_values=json.dumps(old_values, default=str),
            new_values=json.dumps(changes, default=str),
            changed_by=current_user.username,
        )
    )
    db.commit()
    db.refresh(policy)

    logger.info(
        "Offer policy updated by %s: one_offer_policy=%s",
        current_user.username,
        policy.one_offer_policy,
    )
    return PlacementPolicyOut(**policy_payload(policy))


@router.get(
    "/check",
    summary="Preview whether an offer would pass the policy (placement officer only)",
)
def check_policy(
    current_user: PlacementOfficerUser,
    student_id: int = Query(..., description="Register student id"),
    package: str | None = Query(None, description="Candidate package, e.g. '12 LPA'"),
    exclude_record_id: int | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    result = evaluate_offer(
        db, student_id, package, exclude_record_id=exclude_record_id
    )
    db.commit()
    return result
