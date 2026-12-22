"""Officer verification routes (Phase 21).

This is the bridge between the student portal and the official register. Every
student submission and offer letter must be verified here before it can affect
the register.

Endpoints:
    GET  /api/verification/summary                    - Counters for the dashboard
    GET  /api/verification/submissions                - Pending placement submissions
    POST /api/verification/submissions/{id}/approve    - Approve into the register
    POST /api/verification/submissions/{id}/reject     - Reject a submission
    GET  /api/verification/offer-letters              - Uploaded offer letters
    POST /api/verification/offer-letters/{id}/verify   - Verify an offer letter
    POST /api/verification/offer-letters/{id}/reject   - Reject an offer letter
    GET  /api/verification/students                   - Portal accounts
    POST /api/verification/students/{id}/verify        - Verify a student account
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.models.placement_record import PlacementRecord
from app.models.student_user import OfferLetter, StudentUser
from app.services.notification_service.service import notify_verification_event
from app.services.notification_service.store import notify_staff, notify_student
from app.services.offer_policy import evaluate_offer
from app.services.student_link import find_portal_student

router = APIRouter(prefix="/api/verification", tags=["verification"])


def _policy_preview(db: Session, record: PlacementRecord) -> dict[str, Any] | None:
    """Explain how the one-offer policy would treat this pending submission.

    The approval endpoint re-checks the policy because it may change between
    submission and review. Showing the same decision in the queue lets the
    officer see a block before clicking Approve and reach for the audited
    override instead of being surprised by a 409.
    """
    if record.approval_status != "pending":
        return None
    decision = evaluate_offer(
        db,
        record.student_id,
        record.package,
        exclude_record_id=record.id,
    )
    return {
        "one_offer_policy": decision["policy"]["one_offer_policy"],
        "allowed": decision["allowed"],
        "reason": decision["reason"],
        "best_current_package": decision["best_current_package"],
        "active_offer_count": decision["active_offer_count"],
    }


def _submission_payload(
    record: PlacementRecord, policy: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "id": record.id,
        "student_name": record.student.name if record.student else None,
        "roll_number": (
            record.student.registration_number if record.student else None
        ),
        "branch": record.student.branch if record.student else None,
        "company_name": record.company.name if record.company else None,
        "job_role": record.job_role,
        "package": record.package,
        "selection_date": record.selection_date,
        "status": record.status,
        "approval_status": record.approval_status,
        "offer_status": record.offer_status,
        "offer_deadline": record.offer_deadline,
        "joining_date": record.joining_date,
        "offer_status_note": record.offer_status_note,
        "offer_status_updated_at": record.offer_status_updated_at,
        "offer_status_updated_by": record.offer_status_updated_by,
        "created_at": record.created_at,
        "policy": policy,
    }


@router.get("/summary", summary="Verification counters for the dashboard")
def verification_summary(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    return {
        "pending_submissions": db.query(PlacementRecord)
        .filter(PlacementRecord.approval_status == "pending")
        .count(),
        "pending_offer_letters": db.query(OfferLetter)
        .filter(OfferLetter.is_verified.is_(False))
        .count(),
        "unverified_students": db.query(StudentUser)
        .filter(StudentUser.is_verified.is_(False), StudentUser.is_active.is_(True))
        .count(),
    }


# ---------------------------------------------------------------------------
# Placement submissions
# ---------------------------------------------------------------------------


@router.get(
    "/submissions",
    summary="List student-submitted placements (placement officer only)",
)
def list_submissions(
    current_user: PlacementOfficerUser,
    approval_status: str = Query("pending"),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(PlacementRecord).options(
        joinedload(PlacementRecord.student), joinedload(PlacementRecord.company)
    )
    if approval_status != "all":
        query = query.filter(PlacementRecord.approval_status == approval_status)

    records = query.order_by(PlacementRecord.created_at.desc()).limit(200).all()
    return [
        _submission_payload(r, _policy_preview(db, r))
        for r in records
    ]


@router.post(
    "/submissions/{record_id}/approve",
    summary="Approve a student submission into the official register",
)
def approve_submission(
    current_user: PlacementOfficerUser,
    record_id: int,
    background_tasks: BackgroundTasks,
    override: bool = Query(
        False, description="Approve despite the one-offer policy (reason required)"
    ),
    reason: str | None = Query(None, description="Why the policy was overridden"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = db.query(PlacementRecord).filter(PlacementRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Submission not found")
    if record.approval_status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Submission is already {record.approval_status}",
        )

    # The policy is re-checked at approval time: an officer may have enabled it
    # after the student submitted, or the student's other offers may have been
    # approved in the meantime.
    decision = evaluate_offer(
        db,
        record.student_id,
        record.package,
        exclude_record_id=record.id,
    )
    policy_blocked = not decision["allowed"]
    if policy_blocked:
        if not override:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"One-offer policy: {decision['reason']} "
                    "Re-submit with override=true and a reason to approve anyway."
                ),
            )
        if not (reason or "").strip():
            raise HTTPException(
                status_code=400,
                detail="A reason is required when overriding the one-offer policy",
            )

    record.approval_status = "approved"
    record.approved_at = datetime.now(timezone.utc)
    record.approved_by = current_user.username
    record.approved_by_user_id = current_user.id

    student_name = record.student.name if record.student else "A student"
    company_name = record.company.name if record.company else "a company"

    audit_values: dict[str, Any] = {
        "placement_record_id": record.id,
        "source": "student_portal",
        "company": record.company.name if record.company else None,
    }
    if policy_blocked:
        audit_values["policy_override"] = True
        audit_values["policy_override_reason"] = (reason or "").strip()
        audit_values["policy_reason"] = decision["reason"]
    db.add(
        AuditLog(
            table_name="placement_records",
            action="approve",
            new_values=json.dumps(audit_values),
            changed_by=current_user.username,
        )
    )

    # Durable inbox entries commit together with the approval itself.
    notify_staff(
        db,
        category="verification",
        event_type="submission_approved",
        title=f"Submission approved: {student_name}",
        message=(
            f"{current_user.username} approved {student_name}'s submission at "
            f"{company_name}"
            + (" (policy override)" if policy_blocked else "")
        ),
        link="/verification",
        dedupe_key_base=None,
        exclude_user_id=current_user.id,
    )
    portal_student = (
        find_portal_student(db, record.student) if record.student else None
    )
    if portal_student is not None:
        notify_student(
            db,
            student_id=portal_student.id,
            category="verification",
            event_type="submission_approved",
            title=f"Placement approved: {company_name}",
            message=(
                f"Your placement at {company_name} "
                f"({record.job_role or 'role not set'}) has been approved and "
                "added to the official placement register. Review the offer "
                "and record your decision in the student portal."
            ),
        )

    db.commit()
    db.refresh(record)

    logger.info(
        "Submission %s approved by %s", record_id, current_user.username
    )
    background_tasks.add_task(
        notify_verification_event,
        "submission_approved",
        f"Submission approved: {student_name} at {company_name}"
        + (" (policy override)" if policy_blocked else ""),
        record_id=record.id,
    )
    return {
        "message": "Submission approved and added to the official register",
        "record": _submission_payload(record),
    }


@router.post(
    "/submissions/{record_id}/reject",
    summary="Reject a student submission",
)
def reject_submission(
    current_user: PlacementOfficerUser,
    record_id: int,
    background_tasks: BackgroundTasks,
    reason: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = db.query(PlacementRecord).filter(PlacementRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Submission not found")
    if record.approval_status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Submission is already {record.approval_status}",
        )

    record.approval_status = "rejected"
    record.approved_at = datetime.now(timezone.utc)
    record.approved_by = current_user.username

    student_name = record.student.name if record.student else "A student"
    company_name = record.company.name if record.company else "a company"
    reason_text = (reason or "").strip()

    db.add(
        AuditLog(
            table_name="placement_records",
            action="reject",
            new_values=json.dumps(
                {
                    "placement_record_id": record.id,
                    "source": "student_portal",
                    "reason": reason,
                }
            ),
            changed_by=current_user.username,
        )
    )

    notify_staff(
        db,
        category="verification",
        event_type="submission_rejected",
        title=f"Submission rejected: {student_name}",
        message=(
            f"{current_user.username} rejected {student_name}'s submission at "
            f"{company_name}"
            + (f": {reason_text}" if reason_text else "")
        ),
        link="/verification",
        exclude_user_id=current_user.id,
    )
    portal_student = (
        find_portal_student(db, record.student) if record.student else None
    )
    if portal_student is not None:
        notify_student(
            db,
            student_id=portal_student.id,
            category="verification",
            event_type="submission_rejected",
            title=f"Placement submission rejected: {company_name}",
            message=(
                f"Your submission for {company_name} "
                f"({record.job_role or 'role not set'}) was not approved."
                + (
                    f" Reason: {reason_text}"
                    if reason_text
                    else " Contact the placement office for details."
                )
            ),
            severity="warning",
        )

    db.commit()

    logger.info("Submission %s rejected by %s", record_id, current_user.username)
    background_tasks.add_task(
        notify_verification_event,
        "submission_rejected",
        f"Submission rejected: {student_name} at {company_name}",
        record_id=record.id,
    )
    return {"message": "Submission rejected"}


# ---------------------------------------------------------------------------
# Offer letters
# ---------------------------------------------------------------------------


@router.get(
    "/offer-letters",
    summary="List uploaded offer letters (placement officer only)",
)
def list_offer_letters(
    current_user: PlacementOfficerUser,
    verified: bool | None = Query(None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(OfferLetter).options(joinedload(OfferLetter.student))
    if verified is not None:
        query = query.filter(OfferLetter.is_verified.is_(verified))

    letters = query.order_by(OfferLetter.created_at.desc()).limit(200).all()
    return [
        {
            "id": letter.id,
            "student_name": letter.student.name if letter.student else None,
            "roll_number": letter.student.roll_number if letter.student else None,
            "company_name": letter.company_name,
            "file_name": letter.file_name,
            "file_type": letter.file_type,
            "is_verified": letter.is_verified,
            "verification_code": letter.verification_code,
            "verified_by": letter.verified_by,
            "verified_at": letter.verified_at,
            "created_at": letter.created_at,
        }
        for letter in letters
    ]


@router.post(
    "/offer-letters/{letter_id}/verify",
    summary="Verify an uploaded offer letter (placement officer only)",
)
def verify_offer_letter(
    current_user: PlacementOfficerUser,
    letter_id: int,
    notes: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    letter = db.query(OfferLetter).filter(OfferLetter.id == letter_id).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    if letter.is_verified:
        raise HTTPException(status_code=400, detail="Offer letter is already verified")

    letter.is_verified = True
    letter.verified_by = current_user.username
    letter.verified_at = datetime.now(timezone.utc)
    letter.verification_notes = notes

    db.add(
        AuditLog(
            table_name="offer_letters",
            action="verify",
            new_values=json.dumps(
                {"offer_letter_id": letter.id, "company": letter.company_name}
            ),
            changed_by=current_user.username,
        )
    )
    notify_student(
        db,
        student_id=letter.student_id,
        category="verification",
        event_type="offer_letter_verified",
        title=f"Offer letter verified: {letter.company_name}",
        message=(
            f"Your offer letter for {letter.company_name} has been verified "
            f"by the placement office (code {letter.verification_code})."
        ),
        severity="success",
    )
    db.commit()

    logger.info("Offer letter %s verified by %s", letter_id, current_user.username)
    return {
        "message": "Offer letter verified",
        "verification_code": letter.verification_code,
    }


@router.post(
    "/offer-letters/{letter_id}/reject",
    summary="Reject an uploaded offer letter (placement officer only)",
)
def reject_offer_letter(
    current_user: PlacementOfficerUser,
    letter_id: int,
    notes: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    letter = db.query(OfferLetter).filter(OfferLetter.id == letter_id).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Offer letter not found")

    letter.is_verified = False
    letter.verified_by = current_user.username
    letter.verified_at = datetime.now(timezone.utc)
    letter.verification_notes = notes or "Rejected by placement office"

    db.add(
        AuditLog(
            table_name="offer_letters",
            action="reject",
            new_values=json.dumps(
                {
                    "offer_letter_id": letter.id,
                    "company": letter.company_name,
                    "reason": notes,
                }
            ),
            changed_by=current_user.username,
        )
    )
    notify_student(
        db,
        student_id=letter.student_id,
        category="verification",
        event_type="offer_letter_rejected",
        title=f"Offer letter rejected: {letter.company_name}",
        message=(
            f"Your offer letter for {letter.company_name} was not verified. "
            + (f"Reviewer note: {notes}" if notes else "Contact the placement office for details.")
        ),
        severity="warning",
    )
    db.commit()
    return {"message": "Offer letter rejected"}


# ---------------------------------------------------------------------------
# Student accounts
# ---------------------------------------------------------------------------


@router.get(
    "/students",
    summary="List student portal accounts (placement officer only)",
)
def list_student_accounts(
    current_user: PlacementOfficerUser,
    verified: bool | None = Query(None),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(StudentUser)
    if verified is not None:
        query = query.filter(StudentUser.is_verified.is_(verified))
    if search:
        like = f"%{search}%"
        query = query.filter(
            (StudentUser.name.ilike(like))
            | (StudentUser.roll_number.ilike(like))
            | (StudentUser.email.ilike(like))
        )

    students = query.order_by(StudentUser.created_at.desc()).limit(500).all()
    return [
        {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "roll_number": student.roll_number,
            "branch": student.branch,
            "academic_year": student.academic_year,
            "cgpa": student.cgpa,
            "is_verified": student.is_verified,
            "is_active": student.is_active,
            "created_at": student.created_at,
        }
        for student in students
    ]


@router.post(
    "/students/{student_id}/verify",
    summary="Verify a student account so it can submit placements",
)
def verify_student_account(
    current_user: PlacementOfficerUser,
    student_id: int,
    is_verified: bool = Query(True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    student = db.query(StudentUser).filter(StudentUser.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student account not found")

    student.is_verified = is_verified
    db.add(
        AuditLog(
            table_name="student_users",
            action="verify" if is_verified else "unverify",
            new_values=json.dumps(
                {"student_user_id": student.id, "roll_number": student.roll_number}
            ),
            changed_by=current_user.username,
        )
    )
    if is_verified:
        notify_student(
            db,
            student_id=student.id,
            category="verification",
            event_type="student_verified",
            title="Student account verified",
            message=(
                "Your portal account has been verified. You can now submit "
                "placements for placement-office approval and apply to drives."
            ),
            severity="success",
        )
    db.commit()
    return {
        "message": (
            "Student verified" if is_verified else "Student verification removed"
        ),
        "is_verified": student.is_verified,
    }
