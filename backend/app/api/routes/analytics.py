"""Analytics API routes (Phase 19).

Endpoints:
    GET   /api/analytics/dashboard          - Dashboard statistics
    GET   /api/analytics/institution        - Institution report pack
    GET   /api/analytics/offers             - Offer lifecycle analytics
    GET   /api/analytics/trends             - Placement trends over time
    GET   /api/analytics/packages           - Package distribution
    GET   /api/analytics/companies          - Repeat hiring companies
    GET   /api/analytics/years              - Academic year comparison
    GET   /api/analytics/branch-packages    - Branch-wise packages
    GET   /api/analytics/predict/{student_id} - Placement prediction
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get(
    "/dashboard",
    summary="Get dashboard statistics (placement officer only)",
)
def get_dashboard_stats(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict:
    """Get comprehensive dashboard statistics."""
    return analytics_service.get_dashboard_stats(db)


@router.get(
    "/institution",
    summary="Institution-wide placement report (placement officer only)",
)
def get_institution_report(
    current_user: PlacementOfficerUser,
    academic_year: str | None = Query(
        None, description="Limit the cohort to one academic year, e.g. 2025-26"
    ),
    db: Session = Depends(get_db),
) -> dict:
    """Cohort-based placement report used for NAAC/NIRF style submissions."""
    return analytics_service.get_institution_report(db, academic_year)


@router.get(
    "/offers",
    summary="Offer lifecycle analytics (placement officer only)",
)
def get_offer_analytics(
    current_user: PlacementOfficerUser,
    academic_year: str | None = Query(
        None, description="Limit to one academic year, e.g. 2025-26"
    ),
    db: Session = Depends(get_db),
) -> dict:
    """Offer counts by status, student acceptance/joining rates and deadlines."""
    return analytics_service.get_offer_analytics(db, academic_year)


@router.get(
    "/trends",
    summary="Get placement trends over time (placement officer only)",
)
def get_trends(
    current_user: PlacementOfficerUser,
    months: int = Query(12, ge=1, le=60),
    db: Session = Depends(get_db),
) -> dict:
    """Get placement trends over time."""
    return analytics_service.get_placement_trends(db, months)


@router.get(
    "/packages",
    summary="Get package distribution (placement officer only)",
)
def get_package_distribution(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict:
    """Get package distribution histogram."""
    return analytics_service.get_package_distribution(db)


@router.get(
    "/companies/repeat",
    summary="Get repeat hiring companies (placement officer only)",
)
def get_repeat_companies(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> list[dict]:
    """Get companies that hire repeatedly."""
    return analytics_service.get_company_repeat_hiring(db)


@router.get(
    "/funnel",
    summary="Get the application funnel (placement officer only)",
)
def get_funnel(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict:
    """Application stages plus submission approval counts."""
    return analytics_service.get_funnel(db)


@router.get(
    "/years",
    summary="Get academic year comparison (placement officer only)",
)
def get_year_comparison(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> dict:
    """Get placement comparison by academic year."""
    return analytics_service.get_academic_year_comparison(db)


@router.get(
    "/branches",
    summary="Get branch-wise package statistics (placement officer only)",
)
def get_branch_packages(
    current_user: PlacementOfficerUser,
    db: Session = Depends(get_db),
) -> list[dict]:
    """Get branch-wise package statistics."""
    return analytics_service.get_branch_wise_package(db)


@router.get(
    "/predict/{student_id}",
    summary="Get placement prediction for a student (placement officer only)",
)
def get_prediction(
    current_user: PlacementOfficerUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> dict:
    """Get placement prediction for a specific student."""
    return analytics_service.get_placement_prediction(db, student_id)
