"""Bulk import API routes (Phase 16).

Endpoints:
    POST   /api/bulk-import/csv        - Import placement records from CSV
    POST   /api/bulk-import/excel      - Import placement records from Excel
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.services.bulk_import_service import (
    bulk_import_from_csv,
    bulk_import_from_excel,
)

router = APIRouter(prefix="/api/bulk-import", tags=["bulk-import"])


@router.post(
    "/csv",
    summary="Import placement records from CSV file",
)
def bulk_import_csv(
    current_user: PlacementOfficerUser,
    file: UploadFile,
    company_name: str,
    status: str = "Selected",
    db: Session = Depends(get_db),
) -> dict:
    """Import placement records from a CSV file.

    Expected CSV columns: student_name, registration_number, branch, job_role, package, selection_date
    """
    content = file.file.read().decode("utf-8")
    try:
        result = bulk_import_from_csv(db, content, company_name, status)
    except Exception as exc:
        logger.exception("Bulk CSV import failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import failed: {exc}",
        )

    return result


@router.post(
    "/excel",
    summary="Import placement records from Excel file",
)
def bulk_import_excel(
    current_user: PlacementOfficerUser,
    file: UploadFile,
    company_name: str,
    status: str = "Selected",
    db: Session = Depends(get_db),
) -> dict:
    """Import placement records from an Excel file.

    Expected Excel columns: student_name, registration_number, branch, job_role, package, selection_date
    """
    content = file.file.read()
    try:
        result = bulk_import_from_excel(db, content, company_name, status)
    except Exception as exc:
        logger.exception("Bulk Excel import failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import failed: {exc}",
        )

    return result
