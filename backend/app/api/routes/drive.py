"""Placement drive routes (Phase 21).

A drive is a campus recruitment event with eligibility rules, a selection
pipeline and per-student applications.

Endpoints:
    POST   /api/drives                              - Create a drive (officer)
    GET    /api/drives                              - List drives
    GET    /api/drives/open                         - Drives accepting applications
    GET    /api/drives/my/applications               - My applications (student)
    GET    /api/drives/{drive_id}                    - Drive details
    PUT    /api/drives/{drive_id}                    - Update a drive (officer)
    DELETE /api/drives/{drive_id}                    - Delete a drive (officer)
    POST   /api/drives/{drive_id}/apply              - Apply (student, eligibility checked)
    GET    /api/drives/{drive_id}/applications       - Applications (officer)
    PATCH  /api/drives/{drive_id}/applications/{id}  - Advance an application (officer)
    POST   /api/drives/{drive_id}/stages             - Add a stage (officer)
    GET    /api/drives/{drive_id}/stages             - List stages (officer)
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AnyUser, CurrentUser, PlacementOfficerUser, StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.drive import DriveApplication, DriveStage, PlacementDrive
from app.models.student_user import StudentUser
from app.schemas.drive import (
    DriveApplicationOut,
    DriveApplicationUpdate,
    DriveStageCreate,
    DriveStageOut,
    PlacementDriveCreate,
    PlacementDriveOut,
    PlacementDriveUpdate,
)
from app.services.analytics_service import parse_package
from app.services.offer_policy import evaluate_offer
from app.services.student_link import find_register_student

router = APIRouter(prefix="/api/drives", tags=["drives"])

APPLICATION_STAGES = [
    "applied",
    "shortlisted",
    "interviewed",
    "selected",
    "rejected",
]


def _cgpa(value: str | None) -> float | None:
    if not value:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(value))
    return float(match.group(1)) if match else None


def _split(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip().lower() for item in value.split(",") if item.strip()}


def _check_eligibility(drive: PlacementDrive, student: StudentUser) -> str | None:
    """Return an error message when the student is not eligible, else None."""
    minimum = _cgpa(drive.min_cgpa)
    student_cgpa = _cgpa(student.cgpa)
    if minimum is not None and student_cgpa is not None and student_cgpa < minimum:
        return f"Minimum CGPA for this drive is {minimum}"

    branches = _split(drive.eligible_branches)
    if branches and (student.branch or "").strip().lower() not in branches:
        return "Your branch is not eligible for this drive"

    years = _split(drive.eligible_academic_years)
    if years and (student.academic_year or "").strip().lower() not in years:
        return "Your academic year is not eligible for this drive"

    if drive.registration_end is not None:
        deadline = drive.registration_end
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > deadline:
            return "Registration for this drive has closed"

    if drive.status in {"completed", "cancelled"}:
        return f"This drive is {drive.status}"
    return None


# ---------------------------------------------------------------------------
# Drive CRUD
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=PlacementDriveOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a placement drive (placement officer only)",
)
def create_drive(
    current_user: PlacementOfficerUser,
    drive_in: PlacementDriveCreate,
    db: Session = Depends(get_db),
) -> PlacementDriveOut:
    drive = PlacementDrive(**drive_in.model_dump())
    db.add(drive)
    db.commit()
    db.refresh(drive)
    logger.info(
        "Placement drive created by %s: %s", current_user.username, drive.company_name
    )
    return drive


@router.get(
    "",
    response_model=list[PlacementDriveOut],
    summary="List all placement drives",
)
def list_drives(
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[PlacementDriveOut]:
    return (
        db.query(PlacementDrive)
        .order_by(PlacementDrive.drive_date.desc().nulls_last())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get(
    "/open",
    response_model=list[PlacementDriveOut],
    summary="List drives currently accepting applications",
)
def list_open_drives(
    current_user: AnyUser,
    db: Session = Depends(get_db),
) -> list[PlacementDriveOut]:
    """Shared by staff and students: students need this to see what to apply to."""
    return (
        db.query(PlacementDrive)
        .filter(PlacementDrive.status.in_(["scheduled", "ongoing"]))
        .order_by(PlacementDrive.drive_date.asc().nulls_last())
        .all()
    )


@router.get(
    "/my/applications",
    response_model=list[DriveApplicationOut],
    summary="List my drive applications (student only)",
)
def list_my_applications(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[DriveApplicationOut]:
    return (
        db.query(DriveApplication)
        .filter(DriveApplication.student_id == current_user.id)
        .order_by(DriveApplication.created_at.desc())
        .all()
    )


@router.get(
    "/{drive_id}",
    response_model=PlacementDriveOut,
    summary="Get a placement drive by ID",
)
def get_drive(
    current_user: AnyUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> PlacementDriveOut:
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    return drive


@router.put(
    "/{drive_id}",
    response_model=PlacementDriveOut,
    summary="Update a placement drive (placement officer only)",
)
def update_drive(
    current_user: PlacementOfficerUser,
    drive_id: int,
    drive_in: PlacementDriveUpdate,
    db: Session = Depends(get_db),
) -> PlacementDriveOut:
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

    for field, value in drive_in.model_dump(exclude_unset=True).items():
        setattr(drive, field, value)
    db.commit()
    db.refresh(drive)
    return drive


@router.delete(
    "/{drive_id}",
    summary="Delete a placement drive (placement officer only)",
)
def delete_drive(
    current_user: PlacementOfficerUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    db.delete(drive)
    db.commit()
    return {"message": "Drive deleted successfully"}


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------


@router.post(
    "/{drive_id}/apply",
    response_model=DriveApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Apply to a placement drive (student only)",
)
def apply_to_drive(
    current_user: StudentUserDep,
    drive_id: int,
    db: Session = Depends(get_db),
) -> DriveApplicationOut:
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

    problem = _check_eligibility(drive, current_user)
    if problem:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=problem)

    # Applying to a drive is an application, not an offer, but a student under
    # the one-offer policy should not chase a drive whose package would not be
    # allowed anyway. The check only runs when the drive's package is readable.
    register_student = find_register_student(db, current_user)
    drive_package = drive.package_max or drive.package_min
    if register_student is not None and parse_package(drive_package) is not None:
        decision = evaluate_offer(db, register_student.id, drive_package)
        if not decision["allowed"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"One-offer policy: {decision['reason']}",
            )

    existing = (
        db.query(DriveApplication)
        .filter(
            DriveApplication.drive_id == drive_id,
            DriveApplication.student_id == current_user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already applied to this drive",
        )

    application = DriveApplication(
        drive_id=drive_id,
        student_id=current_user.id,
        status="applied",
        applied_at=datetime.now(timezone.utc),
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    logger.info(
        "Student %s applied to drive %s", current_user.email, drive.company_name
    )
    return application


@router.get(
    "/{drive_id}/applications",
    summary="List applications for a drive (placement officer only)",
)
def list_drive_applications(
    current_user: PlacementOfficerUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    applications = (
        db.query(DriveApplication)
        .filter(DriveApplication.drive_id == drive_id)
        .order_by(DriveApplication.created_at.desc())
        .all()
    )
    return [
        {
            "id": application.id,
            "drive_id": application.drive_id,
            "student_id": application.student_id,
            "student_name": (
                application.student.name if application.student else None
            ),
            "roll_number": (
                application.student.roll_number if application.student else None
            ),
            "branch": application.student.branch if application.student else None,
            "cgpa": application.student.cgpa if application.student else None,
            "status": application.status,
            "applied_at": application.applied_at,
        }
        for application in applications
    ]


@router.patch(
    "/{drive_id}/applications/{application_id}",
    response_model=DriveApplicationOut,
    summary="Advance an application through the pipeline (placement officer only)",
)
def update_application(
    current_user: PlacementOfficerUser,
    drive_id: int,
    application_id: int,
    update: DriveApplicationUpdate,
    db: Session = Depends(get_db),
) -> DriveApplicationOut:
    application = (
        db.query(DriveApplication)
        .filter(
            DriveApplication.id == application_id,
            DriveApplication.drive_id == drive_id,
        )
        .first()
    )
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    new_status = update.status.strip().lower()
    if new_status not in APPLICATION_STAGES:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of: {', '.join(APPLICATION_STAGES)}",
        )

    application.status = new_status
    db.commit()
    db.refresh(application)
    logger.info(
        "Application %s moved to %s by %s",
        application_id,
        new_status,
        current_user.username,
    )
    return application


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------


@router.post(
    "/{drive_id}/stages",
    response_model=DriveStageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a stage to a drive (placement officer only)",
)
def add_drive_stage(
    current_user: PlacementOfficerUser,
    drive_id: int,
    stage_in: DriveStageCreate,
    db: Session = Depends(get_db),
) -> DriveStageOut:
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

    stage = DriveStage(
        drive_id=drive_id,
        stage_name=stage_in.stage_name,
        stage_date=stage_in.stage_date,
        status=stage_in.status,
    )
    db.add(stage)
    db.commit()
    db.refresh(stage)
    return stage


@router.get(
    "/{drive_id}/stages",
    response_model=list[DriveStageOut],
    summary="List stages for a drive (placement officer only)",
)
def list_drive_stages(
    current_user: PlacementOfficerUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> list[DriveStageOut]:
    return (
        db.query(DriveStage)
        .filter(DriveStage.drive_id == drive_id)
        .order_by(DriveStage.stage_date.asc().nulls_last())
        .all()
    )
