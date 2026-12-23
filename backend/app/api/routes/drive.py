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

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AnyUser, CurrentUser, PlacementOfficerUser, StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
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
from app.services.drive_eligibility import as_utc, check_eligibility
from app.services.notification_service.store import notify_staff, notify_student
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

FINAL_APPLICATION_STAGES = ("selected", "rejected")


def _audit_snapshot(values: dict[str, Any]) -> str:
    return json.dumps(values, default=str, sort_keys=True)


def _changed(old: Any, new: Any) -> bool:
    if isinstance(old, datetime) and isinstance(new, datetime):
        return as_utc(old) != as_utc(new)
    return old != new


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
    db.flush()
    db.add(
        AuditLog(
            table_name="placement_drives",
            record_id=drive.id,
            action="create",
            new_values=_audit_snapshot(
                {
                    "company_name": drive.company_name,
                    "job_role": drive.job_role,
                    "status": drive.status,
                    "job_type": drive.job_type,
                    "registration_end": drive.registration_end,
                }
            ),
            changed_by=current_user.username,
        )
    )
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


@router.delete(
    "/{drive_id}/applications/me",
    summary="Withdraw my application from a drive (student only)",
)
def withdraw_my_application(
    current_user: StudentUserDep,
    drive_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Withdraw before registration closes, unless already selected/rejected.

    Withdrawing deletes the application row so the student can re-apply while
    registration is open; the withdrawal is audited and staff are notified.
    """
    application = (
        db.query(DriveApplication)
        .filter(
            DriveApplication.drive_id == drive_id,
            DriveApplication.student_id == current_user.id,
        )
        .first()
    )
    if application is None:
        raise HTTPException(
            status_code=404, detail="You have not applied to this drive"
        )

    drive = (
        db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    )
    if drive is None:
        raise HTTPException(status_code=404, detail="Drive not found")
    if drive.status in {"completed", "cancelled"}:
        raise HTTPException(
            status_code=400,
            detail=f"This drive is {drive.status}; applications can no longer be withdrawn",
        )
    if application.status in FINAL_APPLICATION_STAGES:
        raise HTTPException(
            status_code=400,
            detail="Applications with a final decision cannot be withdrawn",
        )
    if drive.registration_end is not None and datetime.now(timezone.utc) > as_utc(
        drive.registration_end
    ):
        raise HTTPException(
            status_code=400, detail="Registration for this drive has closed"
        )

    previous_status = application.status
    db.add(
        AuditLog(
            table_name="drive_applications",
            record_id=application.id,
            action="withdraw",
            old_values=_audit_snapshot(
                {
                    "drive_id": drive_id,
                    "student_id": current_user.id,
                    "status": previous_status,
                }
            ),
            changed_by=current_user.email,
        )
    )
    db.delete(application)
    notify_staff(
        db,
        category="drive",
        event_type="drive_application_withdrawn",
        title=f"Drive application withdrawn: {current_user.name}",
        message=(
            f"{current_user.name} ({current_user.roll_number}) withdrew their "
            f"application for the {drive.company_name} drive."
        ),
        link="/drives",
    )
    db.commit()
    logger.info(
        "Student %s withdrew application from drive %s",
        current_user.email,
        drive.company_name,
    )
    return {"message": "Application withdrawn successfully", "drive_id": drive_id}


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

    updates = drive_in.model_dump(exclude_unset=True)
    for required_field in ("company_name", "status", "job_type"):
        if required_field in updates and updates[required_field] is None:
            raise HTTPException(
                status_code=400,
                detail=f"{required_field} cannot be null",
            )

    old_values: dict[str, Any] = {}
    new_values: dict[str, Any] = {}
    for field, value in updates.items():
        previous = getattr(drive, field)
        if not _changed(previous, value):
            continue
        old_values[field] = previous
        new_values[field] = value
        setattr(drive, field, value)

    if new_values:
        db.add(
            AuditLog(
                table_name="placement_drives",
                record_id=drive.id,
                action="update",
                old_values=_audit_snapshot(old_values),
                new_values=_audit_snapshot(new_values),
                changed_by=current_user.username,
            )
        )
        db.commit()
        db.refresh(drive)
        logger.info(
            "Placement drive %s updated by %s: %s",
            drive.id,
            current_user.username,
            ", ".join(new_values),
        )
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
    db.add(
        AuditLog(
            table_name="placement_drives",
            record_id=drive.id,
            action="delete",
            old_values=_audit_snapshot(
                {
                    "company_name": drive.company_name,
                    "job_role": drive.job_role,
                    "status": drive.status,
                }
            ),
            changed_by=current_user.username,
        )
    )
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

    problem = check_eligibility(drive, current_user)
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
    db.flush()
    db.add(
        AuditLog(
            table_name="drive_applications",
            record_id=application.id,
            action="create",
            new_values=_audit_snapshot(
                {
                    "drive_id": drive_id,
                    "student_id": current_user.id,
                    "status": "applied",
                    "company_name": drive.company_name,
                }
            ),
            changed_by=current_user.email,
        )
    )
    notify_staff(
        db,
        category="drive",
        event_type="drive_application_received",
        title=f"New drive application: {current_user.name}",
        message=(
            f"{current_user.name} ({current_user.roll_number}) applied to the "
            f"{drive.company_name} drive ({drive.job_role or 'role not set'})."
        ),
        link="/drives",
    )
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

    if new_status == application.status:
        return application

    previous_status = application.status
    application.status = new_status
    db.add(
        AuditLog(
            table_name="drive_applications",
            record_id=application.id,
            action="update",
            old_values=_audit_snapshot({"status": previous_status}),
            new_values=_audit_snapshot({"status": new_status}),
            changed_by=current_user.username,
        )
    )

    drive = application.drive
    if drive is not None:
        notify_student(
            db,
            student_id=application.student_id,
            category="drive",
            event_type="drive_application_updated",
            title=f"Application update: {drive.company_name}",
            message=(
                f"Your application for {drive.job_role or 'the role'} at "
                f"{drive.company_name} moved from {previous_status} to "
                f"{new_status}."
            ),
            link="/student",
            severity="success" if new_status == "selected" else "info",
        )

    db.commit()
    db.refresh(application)
    logger.info(
        "Application %s moved from %s to %s by %s",
        application_id,
        previous_status,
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
