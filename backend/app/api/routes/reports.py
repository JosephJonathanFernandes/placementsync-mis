"""Report API routes (Phase 10).

Endpoints:
    GET  /api/reports/placement       - Generate placement register PDF
    GET  /api/reports/company/{name}  - Generate company report PDF
    GET  /api/reports/branch/{name}   - Generate branch report PDF
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.user import User
from app.services.report_service.service import (
    generate_branch_report,
    generate_company_report,
    generate_institution_report,
    generate_placement_report,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get(
    "/placement",
    summary="Generate placement register PDF report",
)
def generate_placement_report_endpoint(
    current_user: CurrentUser,
    company: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    """Generate a PDF placement register report."""
    try:
        pdf_bytes = generate_placement_report(
            db=db,
            company_filter=company,
            branch_filter=branch,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
        )
    except Exception as exc:
        logger.exception("Failed to generate placement report")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report: {exc}",
        )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="placement_report.pdf"'},
    )


@router.get(
    "/institution",
    summary="Generate institution placement report PDF",
)
def generate_institution_report_endpoint(
    current_user: CurrentUser,
    academic_year: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    """Generate the NAAC/NIRF-style institution report as a PDF."""
    try:
        pdf_bytes = generate_institution_report(db=db, academic_year=academic_year)
    except Exception as exc:
        logger.exception("Failed to generate institution report")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report: {exc}",
        )

    filename = (
        f"institution_report_{academic_year}.pdf"
        if academic_year
        else "institution_report.pdf"
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/company/{company_name}",
    summary="Generate company report PDF",
)
def generate_company_report_endpoint(
    current_user: CurrentUser,
    company_name: str,
    db: Session = Depends(get_db),
) -> Response:
    """Generate a PDF report for a specific company."""
    try:
        pdf_bytes = generate_company_report(db=db, company_name=company_name)
    except Exception as exc:
        logger.exception("Failed to generate company report")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report: {exc}",
        )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="company_{company_name}_report.pdf"'},
    )


@router.get(
    "/branch/{branch_name}",
    summary="Generate branch report PDF",
)
def generate_branch_report_endpoint(
    current_user: CurrentUser,
    branch_name: str,
    db: Session = Depends(get_db),
) -> Response:
    """Generate a PDF report for a specific branch."""
    try:
        pdf_bytes = generate_branch_report(db=db, branch_name=branch_name)
    except Exception as exc:
        logger.exception("Failed to generate branch report")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report: {exc}",
        )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="branch_{branch_name}_report.pdf"'},
    )
