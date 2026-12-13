"""Student portal API routes (Phase 11).

Endpoints:
    POST   /api/student/placements          - Create student placement record
    GET    /api/student/placements          - List student's placement records
    GET    /api/student/placements/{id}     - Get a specific placement record
    PUT    /api/student/placements/{id}     - Update a placement record
    DELETE /api/student/placements/{id}     - Delete a placement record
    POST   /api/student/offer-letters       - Upload an offer letter
    GET    /api/student/offer-letters       - List student's offer letters
    GET    /api/student/offer-letters/{id}  - Get offer letter details
    GET    /api/verify/{verification_code}  - Public: verify an offer letter
    GET    /api/student/dashboard           - Student dashboard stats
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.email import Email
from app.models.student_user import OfferLetter, StudentPlacementRecord, StudentUser
from app.schemas.student_user import (
    StudentPlacementRecordCreate,
    StudentPlacementRecordOut,
    StudentPlacementRecordUpdate,
    StudentUserOut,
    VerificationResult,
)
from app.services.excel_service.generator import ExcelService

router = APIRouter(prefix="/api/student", tags=["student-portal"])


# ---------------------------------------------------------------------------
# Student placement records
# ---------------------------------------------------------------------------


@router.post(
    "/placements",
    response_model=StudentPlacementRecordOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a student placement record",
)
def create_placement(
    current_user: StudentUserDep,
    placement: StudentPlacementRecordCreate,
    db: Session = Depends(get_db),
) -> StudentPlacementRecordOut:
    """Create a new placement record for the current student."""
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
        "Student %s created placement record: %s",
        current_user.email,
        company_name,
    )
    return record


@router.get(
    "/placements",
    response_model=list[StudentPlacementRecordOut],
    summary="List student's placement records",
)
def list_placements(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[StudentPlacementRecordOut]:
    """List all placement records for the current student."""
    records = (
        db.query(StudentPlacementRecord)
        .filter(StudentPlacementRecord.student_id == current_user.id)
        .order_by(StudentPlacementRecord.created_at.desc())
        .all()
    )
    return records


@router.get(
    "/placements/{record_id}",
    response_model=StudentPlacementRecordOut,
    summary="Get a specific placement record",
)
def get_placement(
    current_user: StudentUserDep,
    record_id: int,
    db: Session = Depends(get_db),
) -> StudentPlacementRecordOut:
    """Get a specific placement record by ID."""
    record = (
        db.query(StudentPlacementRecord)
        .filter(
            StudentPlacementRecord.id == record_id,
            StudentPlacementRecord.student_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Placement record not found")
    return record


@router.put(
    "/placements/{record_id}",
    response_model=StudentPlacementRecordOut,
    summary="Update a placement record",
)
def update_placement(
    current_user: StudentUserDep,
    record_id: int,
    placement: StudentPlacementRecordUpdate,
    db: Session = Depends(get_db),
) -> StudentPlacementRecordOut:
    """Update a placement record."""
    record = (
        db.query(StudentPlacementRecord)
        .filter(
            StudentPlacementRecord.id == record_id,
            StudentPlacementRecord.student_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Placement record not found")

    update_data = placement.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/placements/{record_id}",
    summary="Delete a placement record",
)
def delete_placement(
    current_user: StudentUserDep,
    record_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Delete a placement record."""
    record = (
        db.query(StudentPlacementRecord)
        .filter(
            StudentPlacementRecord.id == record_id,
            StudentPlacementRecord.student_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Placement record not found")
    db.delete(record)
    db.commit()
    return {"message": "Placement record deleted"}


# ---------------------------------------------------------------------------
# Offer letter upload and verification
# ---------------------------------------------------------------------------


@router.post(
    "/offer-letters",
    status_code=status.HTTP_201_CREATED,
    summary="Upload an offer letter document",
)
def upload_offer_letter(
    current_user: StudentUserDep,
    company_name: str,
    file: UploadFile,
    db: Session = Depends(get_db),
) -> dict:
    """Upload an offer letter document for verification."""
    import os

    # Generate a unique verification code
    verification_code = str(uuid4())

    # Save the file
    upload_dir = "./exports/offer_letters"
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, f"{verification_code}_{file.filename}")
    with open(file_path, "wb") as f:
        f.write(file.file.read())

    offer_letter = OfferLetter(
        student_id=current_user.id,
        company_name=company_name,
        file_path=file_path,
        file_name=file.filename,
        file_type=file.content_type or "application/octet-stream",
        verification_code=verification_code,
    )
    db.add(offer_letter)
    db.commit()
    db.refresh(offer_letter)

    logger.info(
        "Student %s uploaded offer letter for %s",
        current_user.email,
        company_name,
    )

    return {
        "message": "Offer letter uploaded successfully",
        "offer_letter_id": offer_letter.id,
        "verification_code": verification_code,
    }


@router.get(
    "/offer-letters",
    summary="List student's offer letters",
)
def list_offer_letters(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[dict]:
    """List all offer letters for the current student."""
    letters = (
        db.query(OfferLetter)
        .filter(OfferLetter.student_id == current_user.id)
        .order_by(OfferLetter.created_at.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "company_name": l.company_name,
            "file_name": l.file_name,
            "file_type": l.file_type,
            "is_verified": l.is_verified,
            "verification_code": l.verification_code,
            "created_at": l.created_at,
            "updated_at": l.updated_at,
        }
        for l in letters
    ]


@router.get(
    "/offer-letters/{letter_id}",
    summary="Get offer letter details",
)
def get_offer_letter(
    current_user: StudentUserDep,
    letter_id: int,
    db: Session = Depends(get_db),
) -> dict:
    """Get offer letter details."""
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
        "updated_at": letter.updated_at,
    }


@router.get(
    "/verify/{verification_code}",
    summary="Public: Verify an offer letter by verification code",
)
def verify_offer_letter(
    verification_code: str,
    db: Session = Depends(get_db),
) -> VerificationResult:
    """Public endpoint to verify an offer letter by its verification code.
    No authentication required - anyone can verify an offer letter."""
    letter = (
        db.query(OfferLetter)
        .filter(OfferLetter.verification_code == verification_code)
        .first()
    )
    if not letter:
        raise HTTPException(
            status_code=404, detail="Offer letter not found"
        )

    student = db.query(StudentUser).filter(StudentUser.id == letter.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return VerificationResult(
        valid=letter.is_verified,
        company_name=letter.company_name,
        student_name=student.name,
        student_registration_number=student.roll_number,
        message="Offer letter is verified and authentic"
        if letter.is_verified
        else "Offer letter is uploaded but not yet verified by placement office",
    )


# ---------------------------------------------------------------------------
# Student dashboard
# ---------------------------------------------------------------------------


@router.get(
    "/dashboard",
    summary="Student dashboard statistics",
)
def student_dashboard(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> dict:
    """Get student dashboard statistics."""
    placements = (
        db.query(StudentPlacementRecord)
        .filter(StudentPlacementRecord.student_id == current_user.id)
        .all()
    )

    total = len(placements)
    placed = len([p for p in placements if p.status in ("selected", "offered", "joined")])
    pending = len([p for p in placements if p.status in ("applied", "interviewed")])
    rejected = len([p for p in placements if p.status == "rejected"])

    offer_letters = (
        db.query(OfferLetter)
        .filter(OfferLetter.student_id == current_user.id)
        .all()
    )
    offer_letters_uploaded = len(offer_letters)
    offer_letters_verified = len([l for l in offer_letters if l.is_verified])

    packages = [
        float(p.package)
        for p in placements
        if p.package and p.status in ("selected", "offered", "joined")
    ]
    highest_package = max(packages) if packages else None
    average_package = round(sum(packages) / len(packages), 2) if packages else None

    return {
        "student": {
            "name": current_user.name,
            "roll_number": current_user.roll_number,
            "branch": current_user.branch,
            "academic_year": current_user.academic_year,
            "cgpa": current_user.cgpa,
        },
        "stats": {
            "total_applications": total,
            "placed": placed,
            "pending": pending,
            "rejected": rejected,
            "offer_letters_uploaded": offer_letters_uploaded,
            "offer_letters_verified": offer_letters_verified,
        },
        "packages": {
            "highest": highest_package,
            "average": average_package,
        },
    }
