"""Student portal API routes (Phase 21).

The portal is the student-facing half of PlacementSync. It never writes to the
official register directly: a student submission becomes a *pending* placement
record that a placement officer must approve, which preserves the project rule
"automate data entry, do not blindly trust extraction".

Endpoints:
    GET    /api/student/profile                  - Profile + register linkage
    GET    /api/student/dashboard                - Personal statistics
    POST   /api/student/placements               - Add an application to the tracker
    GET    /api/student/placements               - List tracker entries
    PUT    /api/student/placements/{id}          - Update a tracker entry
    DELETE /api/student/placements/{id}          - Delete a tracker entry
    POST   /api/student/submissions              - Submit a placement for officer review
    GET    /api/student/submissions              - List own submissions and their status
    GET    /api/student/official-records         - Approved records from the register
    GET    /api/student/offer-policy             - Preview the one-offer policy
    POST   /api/student/offers/{id}/respond      - Accept or decline one of your offers
    POST   /api/student/offer-letters            - Upload an offer letter
    GET    /api/student/offer-letters            - List own offer letters
    GET    /api/student/offer-letters/{id}       - Offer letter details
    GET    /api/student/verify/{code}            - Public offer letter verification
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.company import Company
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.models.student_user import OfferLetter, StudentPlacementRecord, StudentUser
from app.schemas.offer import OfferStatusUpdate
from app.schemas.student_user import (
    StudentPlacementRecordCreate,
    StudentPlacementRecordOut,
    StudentPlacementRecordUpdate,
    SubmissionCreate,
    SubmissionOut,
    VerificationResult,
)
from app.services.notification_service.service import notify_verification_event
from app.services.notification_service.store import notify_staff
from app.services.offer_policy import (
    apply_offer_status,
    evaluate_offer,
    get_or_create_policy,
    policy_payload,
)
from app.services.student_link import find_register_student

router = APIRouter(prefix="/api/student", tags=["student-portal"])

ALLOWED_OFFER_LETTER_TYPES = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}
MAX_OFFER_LETTER_BYTES = 10 * 1024 * 1024  # 10 MB
OFFER_LETTER_DIR = os.path.join("exports", "offer_letters")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _serialise_submission(record: PlacementRecord) -> SubmissionOut:
    return SubmissionOut(
        id=record.id,
        company_name=record.company.name if record.company else "",
        job_role=record.job_role,
        package=record.package,
        selection_date=record.selection_date,
        status=record.status,
        approval_status=record.approval_status,
        approved_by=record.approved_by,
        approved_at=record.approved_at,
        offer_status=record.offer_status,
        offer_deadline=record.offer_deadline,
        joining_date=record.joining_date,
        offer_status_note=record.offer_status_note,
        offer_status_updated_at=record.offer_status_updated_at,
        offer_status_updated_by=record.offer_status_updated_by,
        created_at=record.created_at,
    )


# ---------------------------------------------------------------------------
# Profile and dashboard
# ---------------------------------------------------------------------------


@router.get("/profile", summary="Get the student profile and register linkage")
def get_profile(current_user: StudentUserDep, db: Session = Depends(get_db)) -> dict:
    """Return the student profile plus whether a register row was matched."""
    register_student = find_register_student(db, current_user)
    approved = 0
    if register_student is not None:
        approved = (
            db.query(PlacementRecord)
            .filter(
                PlacementRecord.student_id == register_student.id,
                PlacementRecord.approval_status == "approved",
            )
            .count()
        )
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "roll_number": current_user.roll_number,
        "branch": current_user.branch,
        "academic_year": current_user.academic_year,
        "cgpa": current_user.cgpa,
        "phone": current_user.phone,
        "is_verified": current_user.is_verified,
        "register_linked": register_student is not None,
        "register_student_name": register_student.name if register_student else None,
        "official_placement_count": approved,
    }


@router.get("/dashboard", summary="Student dashboard statistics")
def student_dashboard(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> dict:
    """Get statistics for the signed-in student."""
    tracker = (
        db.query(StudentPlacementRecord)
        .filter(StudentPlacementRecord.student_id == current_user.id)
        .all()
    )

    register_student = find_register_student(db, current_user)
    submissions: list[PlacementRecord] = []
    if register_student is not None:
        submissions = (
            db.query(PlacementRecord)
            .filter(PlacementRecord.student_id == register_student.id)
            .order_by(PlacementRecord.created_at.desc())
            .all()
        )

    approved = [s for s in submissions if s.approval_status == "approved"]
    pending = [s for s in submissions if s.approval_status == "pending"]

    packages: list[float] = []
    for record in approved:
        if not record.package:
            continue
        match = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(record.package))
        if match:
            packages.append(float(match.group(1)))

    offer_letters = (
        db.query(OfferLetter)
        .filter(OfferLetter.student_id == current_user.id)
        .all()
    )

    return {
        "student": {
            "name": current_user.name,
            "roll_number": current_user.roll_number,
            "branch": current_user.branch,
            "academic_year": current_user.academic_year,
            "cgpa": current_user.cgpa,
        },
        "register_linked": register_student is not None,
        "stats": {
            "applications_tracked": len(tracker),
            "submissions_total": len(submissions),
            "submissions_pending": len(pending),
            "official_placements": len(approved),
            "offer_letters_uploaded": len(offer_letters),
            "offer_letters_verified": len([o for o in offer_letters if o.is_verified]),
        },
        "packages": {
            "highest": max(packages) if packages else None,
            "average": round(sum(packages) / len(packages), 2) if packages else None,
        },
    }


# ---------------------------------------------------------------------------
# Application tracker (private to the student)
# ---------------------------------------------------------------------------


@router.post(
    "/placements",
    response_model=StudentPlacementRecordOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add an application to your tracker",
)
def create_placement(
    current_user: StudentUserDep,
    placement: StudentPlacementRecordCreate,
    db: Session = Depends(get_db),
) -> StudentPlacementRecordOut:
    """Track an application (applied / interviewed / selected ...)."""
    record = StudentPlacementRecord(
        student_id=current_user.id,
        company_name=placement.company_name,
        job_role=placement.job_role,
        package=placement.package,
        selection_date=placement.selection_date,
        status=placement.status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info(
        "Student %s added tracker entry for %s",
        current_user.email,
        placement.company_name,
    )
    return record


@router.get(
    "/placements",
    response_model=list[StudentPlacementRecordOut],
    summary="List your tracked applications",
)
def list_placements(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[StudentPlacementRecordOut]:
    return (
        db.query(StudentPlacementRecord)
        .filter(StudentPlacementRecord.student_id == current_user.id)
        .order_by(StudentPlacementRecord.created_at.desc())
        .all()
    )


@router.put(
    "/placements/{record_id}",
    response_model=StudentPlacementRecordOut,
    summary="Update a tracked application",
)
def update_placement(
    current_user: StudentUserDep,
    record_id: int,
    placement: StudentPlacementRecordUpdate,
    db: Session = Depends(get_db),
) -> StudentPlacementRecordOut:
    record = (
        db.query(StudentPlacementRecord)
        .filter(
            StudentPlacementRecord.id == record_id,
            StudentPlacementRecord.student_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Tracked application not found")

    for field, value in placement.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/placements/{record_id}",
    summary="Delete a tracked application",
)
def delete_placement(
    current_user: StudentUserDep,
    record_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    record = (
        db.query(StudentPlacementRecord)
        .filter(
            StudentPlacementRecord.id == record_id,
            StudentPlacementRecord.student_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Tracked application not found")
    db.delete(record)
    db.commit()
    return {"message": "Tracked application deleted"}


# ---------------------------------------------------------------------------
# Submissions -> officer review queue
# ---------------------------------------------------------------------------


@router.post(
    "/submissions",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a placement for placement-officer verification",
)
def create_submission(
    current_user: StudentUserDep,
    submission: SubmissionCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SubmissionOut:
    """Create a pending placement record.

    The record is created with ``approval_status="pending"`` so it appears in
    the officer's review queue and never in the official register until it is
    approved.
    """
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Your account is not verified yet. Ask the placement office to "
                "verify your roll number before submitting a placement."
            ),
        )

    register_student = find_register_student(db, current_user)
    if register_student is None:
        register_student = Student(
            name=current_user.name,
            registration_number=current_user.roll_number,
            branch=current_user.branch,
        )
        db.add(register_student)
        db.flush()

    company = db.query(Company).filter(Company.name == submission.company_name).first()
    if not company:
        company = Company(name=submission.company_name)
        db.add(company)
        db.flush()

    duplicates = (
        db.query(PlacementRecord)
        .filter(
            PlacementRecord.student_id == register_student.id,
            PlacementRecord.company_id == company.id,
        )
        .all()
    )
    for existing in duplicates:
        if (existing.job_role or "").strip().lower() == (
            submission.job_role or ""
        ).strip().lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A submission for this company and role already exists "
                    f"(status: {existing.approval_status})."
                ),
            )

    decision = evaluate_offer(db, register_student.id, submission.package)
    if not decision["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"One-offer policy: {decision['reason']}",
        )

    record = PlacementRecord(
        student_id=register_student.id,
        company_id=company.id,
        job_role=submission.job_role,
        package=submission.package,
        selection_date=submission.selection_date,
        status=submission.status,
        approval_status="pending",
    )
    db.add(record)
    notify_staff(
        db,
        category="verification",
        event_type="new_submission",
        title=f"New submission: {current_user.name} at {submission.company_name}",
        message=(
            f"{current_user.name} ({current_user.roll_number}) submitted a "
            f"placement at {submission.company_name} "
            f"({submission.job_role or 'role not set'}) awaiting verification."
        ),
        link="/verification",
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A submission for this company and role already exists.",
        )
    db.refresh(record)

    logger.info(
        "Student %s submitted placement for review: %s (%s)",
        current_user.email,
        submission.company_name,
        submission.job_role,
    )
    background_tasks.add_task(
        notify_verification_event,
        "new_submission",
        f"New submission awaiting verification: {current_user.name} at {submission.company_name}",
        record_id=record.id,
    )
    return _serialise_submission(record)


@router.get(
    "/submissions",
    response_model=list[SubmissionOut],
    summary="List your submissions and their approval status",
)
def list_submissions(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[SubmissionOut]:
    register_student = find_register_student(db, current_user)
    if register_student is None:
        return []
    records = (
        db.query(PlacementRecord)
        .filter(PlacementRecord.student_id == register_student.id)
        .order_by(PlacementRecord.created_at.desc())
        .all()
    )
    return [_serialise_submission(r) for r in records]


@router.get(
    "/official-records",
    response_model=list[SubmissionOut],
    summary="List your approved placements from the official register",
)
def list_official_records(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[SubmissionOut]:
    register_student = find_register_student(db, current_user)
    if register_student is None:
        return []
    records = (
        db.query(PlacementRecord)
        .filter(
            PlacementRecord.student_id == register_student.id,
            PlacementRecord.approval_status == "approved",
        )
        .order_by(PlacementRecord.selection_date.desc())
        .all()
    )
    return [_serialise_submission(r) for r in records]


@router.get(
    "/offer-policy",
    summary="Preview the one-offer policy for a candidate package",
)
def preview_offer_policy(
    current_user: StudentUserDep,
    package: str | None = Query(
        None, description="Candidate package, e.g. '12 LPA'"
    ),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Let a student check the policy before submitting.

    The answer is deliberately identical to the one the submission and approval
    paths use, so the portal cannot promise something the officer later blocks.
    A student whose roll number is not linked to the register yet gets a clear
    "not linked" answer instead of a misleading pass.
    """
    register_student = find_register_student(db, current_user)
    if register_student is None:
        policy = get_or_create_policy(db)
        db.commit()
        db.refresh(policy)
        return {
            "register_linked": False,
            "allowed": True,
            "reason": (
                "Your roll number is not linked to the placement register yet; "
                "the one-offer policy will be checked once the placement office "
                "links it."
            ),
            "new_package": None,
            "best_current_package": None,
            "active_offer_count": 0,
            "active_offers": [],
            "policy": policy_payload(policy),
        }

    result = evaluate_offer(db, register_student.id, package)
    db.commit()
    result["register_linked"] = True
    return result


@router.post(
    "/offers/{record_id}/respond",
    response_model=SubmissionOut,
    summary="Accept or decline one of your approved offers",
)
def respond_to_offer(
    current_user: StudentUserDep,
    record_id: int,
    payload: OfferStatusUpdate,
    db: Session = Depends(get_db),
) -> SubmissionOut:
    """Students may accept or decline their own approved offers.

    The officer remains able to change any offer status from the register; this
    endpoint only records the student's own decision.
    """
    decision = (payload.offer_status or "").strip().lower()
    if decision not in {"accepted", "declined"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can only accept or decline an offer",
        )

    register_student = find_register_student(db, current_user)
    if register_student is None:
        raise HTTPException(status_code=404, detail="Offer not found")

    record = (
        db.query(PlacementRecord)
        .filter(
            PlacementRecord.id == record_id,
            PlacementRecord.student_id == register_student.id,
            PlacementRecord.approval_status == "approved",
        )
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Offer not found")

    apply_offer_status(
        db,
        record,
        status=decision,
        actor=current_user.email,
        note=payload.note,
        action="student_offer_response",
    )
    company_name = record.company.name if record.company else "a company"
    notify_staff(
        db,
        category="offer",
        event_type="student_offer_response",
        title=f"Offer {decision}: {current_user.name} at {company_name}",
        message=(
            f"{current_user.name} ({current_user.roll_number}) {decision} the "
            f"{company_name} offer"
            + (f". Note: {payload.note.strip()}" if (payload.note or "").strip() else ".")
        ),
        link="/offers",
    )
    db.commit()
    db.refresh(record)

    logger.info(
        "Student %s marked offer %s as %s",
        current_user.email,
        record_id,
        decision,
    )
    return _serialise_submission(record)


# ---------------------------------------------------------------------------
# Offer letters
# ---------------------------------------------------------------------------


@router.post(
    "/offer-letters",
    status_code=status.HTTP_201_CREATED,
    summary="Upload an offer letter for verification",
)
def upload_offer_letter(
    current_user: StudentUserDep,
    company_name: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Store an offer letter and return a shareable verification code."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_OFFER_LETTER_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, PNG and JPEG offer letters are accepted",
        )

    payload = file.file.read()
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty"
        )
    if len(payload) > MAX_OFFER_LETTER_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Offer letter must be 10 MB or smaller",
        )

    verification_code = uuid4().hex
    safe_name = os.path.basename(file.filename or "offer_letter")
    extension = ALLOWED_OFFER_LETTER_TYPES[content_type]
    stored_name = f"{verification_code}{extension}"

    os.makedirs(OFFER_LETTER_DIR, exist_ok=True)
    file_path = os.path.join(OFFER_LETTER_DIR, stored_name)
    with open(file_path, "wb") as handle:
        handle.write(payload)

    offer_letter = OfferLetter(
        student_id=current_user.id,
        company_name=company_name,
        file_path=file_path,
        file_name=safe_name,
        file_type=content_type,
        verification_code=verification_code,
    )
    db.add(offer_letter)
    notify_staff(
        db,
        category="verification",
        event_type="offer_letter_uploaded",
        title=f"Offer letter uploaded: {current_user.name}",
        message=(
            f"{current_user.name} ({current_user.roll_number}) uploaded an offer "
            f"letter for {company_name} and it is awaiting verification."
        ),
        link="/verification",
    )
    db.commit()
    db.refresh(offer_letter)

    logger.info(
        "Student %s uploaded an offer letter for %s", current_user.email, company_name
    )
    return {
        "message": "Offer letter uploaded. The placement office will verify it.",
        "offer_letter_id": offer_letter.id,
        "verification_code": verification_code,
    }


@router.get(
    "/offer-letters",
    summary="List your offer letters",
)
def list_offer_letters(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    letters = (
        db.query(OfferLetter)
        .filter(OfferLetter.student_id == current_user.id)
        .order_by(OfferLetter.created_at.desc())
        .all()
    )
    return [
        {
            "id": letter.id,
            "company_name": letter.company_name,
            "file_name": letter.file_name,
            "file_type": letter.file_type,
            "is_verified": letter.is_verified,
            "verification_code": letter.verification_code,
            "verification_notes": letter.verification_notes,
            "created_at": letter.created_at,
        }
        for letter in letters
    ]


@router.get(
    "/offer-letters/{letter_id}",
    summary="Get one of your offer letters",
)
def get_offer_letter(
    current_user: StudentUserDep,
    letter_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    letter = (
        db.query(OfferLetter)
        .filter(
            OfferLetter.id == letter_id,
            OfferLetter.student_id == current_user.id,
        )
        .first()
    )
    if not letter:
        raise HTTPException(status_code=404, detail="Offer letter not found")
    return {
        "id": letter.id,
        "company_name": letter.company_name,
        "file_name": letter.file_name,
        "file_type": letter.file_type,
        "verification_code": letter.verification_code,
        "is_verified": letter.is_verified,
        "verified_by": letter.verified_by,
        "verified_at": letter.verified_at,
        "verification_notes": letter.verification_notes,
        "created_at": letter.created_at,
    }


@router.get(
    "/verify/{verification_code}",
    response_model=VerificationResult,
    summary="Public: verify an offer letter by verification code",
)
def verify_offer_letter(
    verification_code: str,
    db: Session = Depends(get_db),
) -> VerificationResult:
    """Public verification endpoint for recruiters and parents."""
    letter = (
        db.query(OfferLetter)
        .filter(OfferLetter.verification_code == verification_code)
        .first()
    )
    if not letter:
        raise HTTPException(status_code=404, detail="Offer letter not found")

    student = db.query(StudentUser).filter(StudentUser.id == letter.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return VerificationResult(
        valid=letter.is_verified,
        company_name=letter.company_name,
        student_name=student.name,
        student_roll_number=student.roll_number,
        message=(
            "Offer letter is verified by the placement office"
            if letter.is_verified
            else "Offer letter is uploaded but not yet verified by the placement office"
        ),
    )
