"""Public aggregate statistics (Phase 23).

This is the only unauthenticated data endpoint. It exposes counts, rates and
company names — never a student name, registration number, email or phone. The
service whitelists the fields explicitly.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get(
    "/placement-stats",
    summary="Public placement statistics (aggregate only, no authentication)",
)
def public_placement_stats(
    academic_year: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Aggregate placement numbers for a public website or notice board."""
    return analytics_service.get_public_placement_stats(db, academic_year)
