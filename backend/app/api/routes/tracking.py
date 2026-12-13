"""Tracking API routes (Phase 14-15).

Endpoints:
    # Student Eligibility
    POST   /api/tracking/eligibility          - Create eligibility record
    GET    /api/tracking/eligibility/{sid}    - Get student eligibility
    PUT    /api/tracking/eligibility/{sid}    - Update eligibility

    # Alumni Tracking
    POST   /api/tracking/alumni               - Create alumni record
    GET    /api/tracking/alumni/{sid}         - Get alumni record
    PUT    /api/tracking/alumni/{sid}         - Update alumni record

    # Higher Studies Tracking
    POST   /api/tracking/higher-studies       - Create higher studies record
    GET    /api/tracking/higher-studies/{sid} - Get higher studies record
    PUT    /api/tracking/higher-studies/{sid} - Update higher studies record

    # Entrepreneurship Tracking
    POST   /api/tracking/entrepreneurship     - Create entrepreneurship record
    GET    /api/tracking/entrepreneurship/{sid} - Get entrepreneurship record
    PUT    /api/tracking/entrepreneurship/{sid} - Update entrepreneurship record

    # Government Job Tracking
    POST   /api/tracking/govt-job             - Create govt job record
    GET    /api/tracking/govt-job/{sid}       - Get govt job record
    PUT    /api/tracking/govt-job/{sid}       - Update govt job record

    # Dashboard
    GET    /api/tracking/dashboard            - Get all tracking stats
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser, StudentUserDep
from app.core.database import get_db
from app.core.logging import logger
from app.models.student_user import StudentUser
from app.models.tracking import (
    AlumniTracking,
    EntrepreneurshipTracking,
    GovernmentJobTracking,
    HigherStudiesTracking,
    StudentEligibility,
)
from app.schemas.tracking import (
    AlumniTrackingCreate,
    AlumniTrackingOut,
    EntrepreneurshipTrackingCreate,
    EntrepreneurshipTrackingOut,
    GovernmentJobTrackingCreate,
    GovernmentJobTrackingOut,
    HigherStudiesTrackingCreate,
    HigherStudiesTrackingOut,
    StudentEligibilityCreate,
    StudentEligibilityOut,
    StudentEligibilityUpdate,
)

router = APIRouter(prefix="/api/tracking", tags=["tracking"])


# ---------------------------------------------------------------------------
# Student Eligibility
# ---------------------------------------------------------------------------


@router.post(
    "/eligibility",
    response_model=StudentEligibilityOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create/update student eligibility (student only)",
)
def create_or_update_eligibility(
    current_user: StudentUserDep,
    eligibility_in: StudentEligibilityCreate,
    db: Session = Depends(get_db),
) -> StudentEligibilityOut:
    """Create or update student eligibility record."""
    existing = (
        db.query(StudentEligibility)
        .filter(
            StudentEligibility.student_id == current_user.id,
            StudentEligibility.semester == eligibility_in.semester,
        )
        .first()
    )
    if existing:
        for field, value in eligibility_in.model_dump(exclude_unset=True).items():
            setattr(existing, field, value)
        db.commit()
        db.refresh(existing)
        return existing

    eligibility = StudentEligibility(
        student_id=current_user.id,
        **eligibility_in.model_dump(),
    )
    db.add(eligibility)
    db.commit()
    db.refresh(eligibility)
    return eligibility


@router.get(
    "/eligibility/{student_id}",
    response_model=StudentEligibilityOut,
    summary="Get student eligibility (placement officer only)",
)
def get_eligibility(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> StudentEligibilityOut:
    """Get student eligibility by student ID."""
    eligibility = (
        db.query(StudentEligibility)
        .filter(StudentEligibility.student_id == student_id)
        .order_by(StudentEligibility.semester.desc())
        .first()
    )
    if not eligibility:
        raise HTTPException(status_code=404, detail="Eligibility record not found")
    return eligibility


# ---------------------------------------------------------------------------
# Alumni Tracking
# ---------------------------------------------------------------------------


@router.post(
    "/alumni",
    response_model=AlumniTrackingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create alumni tracking record (student only)",
)
def create_alumni_tracking(
    current_user: StudentUserDep,
    tracking_in: AlumniTrackingCreate,
    db: Session = Depends(get_db),
) -> AlumniTrackingOut:
    """Create alumni tracking record for current student."""
    existing = (
        db.query(AlumniTracking)
        .filter(AlumniTracking.student_id == current_user.id)
        .first()
    )
    if existing:
        for field, value in tracking_in.model_dump(exclude_unset=True).items():
            setattr(existing, field, value)
        db.commit()
        db.refresh(existing)
        return existing

    tracking = AlumniTracking(
        student_id=current_user.id,
        **tracking_in.model_dump(),
    )
    db.add(tracking)
    db.commit()
    db.refresh(tracking)
    return tracking


@router.get(
    "/alumni/{student_id}",
    response_model=AlumniTrackingOut,
    summary="Get alumni tracking record (placement officer only)",
)
def get_alumni_tracking(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> AlumniTrackingOut:
    """Get alumni tracking record by student ID."""
    tracking = (
        db.query(AlumniTracking)
        .filter(AlumniTracking.student_id == student_id)
        .first()
    )
    if not tracking:
        raise HTTPException(status_code=404, detail="Alumni tracking record not found")
    return tracking


# ---------------------------------------------------------------------------
# Higher Studies Tracking
# ---------------------------------------------------------------------------


@router.post(
    "/higher-studies",
    response_model=HigherStudiesTrackingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create higher studies record (student only)",
)
def create_higher_studies(
    current_user: StudentUserDep,
    tracking_in: HigherStudiesTrackingCreate,
    db: Session = Depends(get_db),
) -> HigherStudiesTrackingOut:
    """Create higher studies tracking record for current student."""
    tracking = HigherStudiesTracking(
        student_id=current_user.id,
        **tracking_in.model_dump(),
    )
    db.add(tracking)
    db.commit()
    db.refresh(tracking)
    return tracking


@router.get(
    "/higher-studies/{student_id}",
    response_model=list[HigherStudiesTrackingOut],
    summary="Get higher studies records (placement officer only)",
)
def get_higher_studies(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> list[HigherStudiesTrackingOut]:
    """Get higher studies records by student ID."""
    return (
        db.query(HigherStudiesTracking)
        .filter(HigherStudiesTracking.student_id == student_id)
        .all()
    )


# ---------------------------------------------------------------------------
# Entrepreneurship Tracking
# ---------------------------------------------------------------------------


@router.post(
    "/entrepreneurship",
    response_model=EntrepreneurshipTrackingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create entrepreneurship record (student only)",
)
def create_entrepreneurship(
    current_user: StudentUserDep,
    tracking_in: EntrepreneurshipTrackingCreate,
    db: Session = Depends(get_db),
) -> EntrepreneurshipTrackingOut:
    """Create entrepreneurship record for current student."""
    tracking = EntrepreneurshipTracking(
        student_id=current_user.id,
        **tracking_in.model_dump(),
    )
    db.add(tracking)
    db.commit()
    db.refresh(tracking)
    return tracking


@router.get(
    "/entrepreneurship/{student_id}",
    response_model=list[EntrepreneurshipTrackingOut],
    summary="Get entrepreneurship records (placement officer only)",
)
def get_entrepreneurship(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> list[EntrepreneurshipTrackingOut]:
    """Get entrepreneurship records by student ID."""
    return (
        db.query(EntrepreneurshipTracking)
        .filter(EntrepreneurshipTracking.student_id == student_id)
        .all()
    )


# ---------------------------------------------------------------------------
# Government Job Tracking
# ---------------------------------------------------------------------------


@router.post(
    "/govt-job",
    response_model=GovernmentJobTrackingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create government job record (student only)",
)
def create_govt_job(
    current_user: StudentUserDep,
    tracking_in: GovernmentJobTrackingCreate,
    db: Session = Depends(get_db),
) -> GovernmentJobTrackingOut:
    """Create government job tracking record for current student."""
    tracking = GovernmentJobTracking(
        student_id=current_user.id,
        **tracking_in.model_dump(),
    )
    db.add(tracking)
    db.commit()
    db.refresh(tracking)
    return tracking


@router.get(
    "/govt-job/{student_id}",
    response_model=list[GovernmentJobTrackingOut],
    summary="Get government job records (placement officer only)",
)
def get_govt_job(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> list[GovernmentJobTrackingOut]:
    """Get government job records by student ID."""
    return (
        db.query(GovernmentJobTracking)
        .filter(GovernmentJobTracking.student_id == student_id)
        .all()
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@router.get(
    "/dashboard",
    summary="Get tracking dashboard statistics",
)
def tracking_dashboard(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict:
    """Get tracking dashboard statistics."""
    total_students = (
        db.query(StudentUser)
        .filter(StudentUser.is_active == True)  # noqa: E712
        .count()
    )

    eligible_students = (
        db.query(StudentEligibility)
        .filter(StudentEligibility.is_eligible == True)  # noqa: E712
        .distinct(StudentEligibility.student_id)
        .count()
    )

    alumni_count = db.query(AlumniTracking).count()
    higher_studies_count = db.query(HigherStudiesTracking).count()
    entrepreneurship_count = db.query(EntrepreneurshipTracking).count()
    govt_job_count = db.query(GovernmentJobTracking).count()

    return {
        "total_students": total_students,
        "eligible_students": eligible_students,
        "alumni_tracked": alumni_count,
        "higher_studies_tracked": higher_studies_count,
        "entrepreneurship_tracked": entrepreneurship_count,
        "govt_job_tracked": govt_job_count,
    }
