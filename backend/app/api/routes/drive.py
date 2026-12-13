"""Placement Drive routes (Phase 12).

Endpoints:
    POST   /api/drives                    - Create a placement drive (admin/officer)
    GET    /api/drives                    - List all drives
    GET    /api/drives/{id}               - Get a specific drive
    PUT    /api/drives/{id}               - Update a drive (admin/officer)
    DELETE /api/drives/{id}               - Delete a drive (admin)
    POST   /api/drives/{id}/apply         - Apply to a drive (student)
    GET    /api/drives/{id}/applications  - List applications for a drive (officer)
    POST   /api/drives/{id}/stages        - Add a stage to a drive (officer)
    GET    /api/drives/{id}/stages        - List stages for a drive (officer)
    GET    /api/drives/my/applications    - List my drive applications (student)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser, StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.drive import DriveApplication, DriveStage, PlacementDrive
from app.models.student_user import StudentUser
from app.schemas.drive import (
    DriveApplicationCreate,
    DriveApplicationOut,
    DriveStageCreate,
    DriveStageOut,
    PlacementDriveCreate,
    PlacementDriveOut,
    PlacementDriveUpdate,
)

router = APIRouter(prefix="/api/drives", tags=["drives"])


# ---------------------------------------------------------------------------
# Drive CRUD (admin/officer)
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
    """Create a new placement drive."""
    drive = PlacementDrive(**drive_in.model_dump())
    db.add(drive)
    db.commit()
    db.refresh(drive)
    logger.info(
        "Placement drive created by %s: %s",
        current_user.username,
        drive.company_name,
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
    """List all placement drives."""
    drives = (
        db.query(PlacementDrive)
        .order_by(PlacementDrive.drive_date.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return drives


@router.get(
    "/{drive_id}",
    response_model=PlacementDriveOut,
    summary="Get a placement drive by ID",
)
def get_drive(
    current_user: CurrentUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> PlacementDriveOut:
    """Get a placement drive by ID."""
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
    """Update a placement drive."""
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

    update_data = drive_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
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
    """Delete a placement drive."""
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    db.delete(drive)
    db.commit()
    return {"message": "Drive deleted successfully"}


# ---------------------------------------------------------------------------
# Drive applications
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
    """Apply to a placement drive."""
    drive = db.query(PlacementDrive).filter(PlacementDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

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
            detail="Already applied to this drive",
        )

    application = DriveApplication(
        drive_id=drive_id,
        student_id=current_user.id,
        status="applied",
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    logger.info(
        "Student %s applied to drive %s",
        current_user.email,
        drive.company_name,
    )
    return application


@router.get(
    "/{drive_id}/applications",
    response_model=list[DriveApplicationOut],
    summary="List applications for a drive (placement officer only)",
)
def list_drive_applications(
    current_user: PlacementOfficerUser,
    drive_id: int,
    db: Session = Depends(get_db),
) -> list[DriveApplicationOut]:
    """List all applications for a drive."""
    applications = (
        db.query(DriveApplication)
        .filter(DriveApplication.drive_id == drive_id)
        .order_by(DriveApplication.created_at.desc())
        .all()
    )
    return applications


@router.get(
    "/my/applications",
    response_model=list[DriveApplicationOut],
    summary="List my drive applications (student only)",
)
def list_my_applications(
    current_user: StudentUserDep,
    db: Session = Depends(get_db),
) -> list[DriveApplicationOut]:
    """List all drive applications for the current student."""
    applications = (
        db.query(DriveApplication)
        .filter(DriveApplication.student_id == current_user.id)
        .order_by(DriveApplication.created_at.desc())
        .all()
    )
    return applications


# ---------------------------------------------------------------------------
# Drive stages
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
    """Add a selection stage to a drive."""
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
    """List all stages for a drive."""
    stages = (
        db.query(DriveStage)
        .filter(DriveStage.drive_id == drive_id)
        .order_by(DriveStage.created_at.desc())
        .all()
    )
    return stages
