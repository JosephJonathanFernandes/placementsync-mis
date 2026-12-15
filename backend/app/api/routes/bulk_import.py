"""Bulk import routes (Phase 21).

Endpoints:
    GET  /api/bulk-import/template  - Download a CSV template
    POST /api/bulk-import/csv       - Import placement records from CSV
    POST /api/bulk-import/excel     - Import placement records from Excel
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.services.bulk_import_service import (
    bulk_import_from_csv,
    bulk_import_from_excel,
)

router = APIRouter(prefix="/api/bulk-import", tags=["bulk-import"])

TEMPLATE_COLUMNS = [
    "student_name",
    "registration_number",
    "branch",
    "job_role",
    "package",
    "selection_date",
    "status",
]

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def _audit(db: Session, username: str, payload: dict[str, Any]) -> None:
    db.add(
        AuditLog(
            table_name="placement_records",
            action="bulk_import",
            new_values=json.dumps(payload),
            changed_by=username,
        )
    )
    db.commit()


@router.get("/template", summary="Download a CSV import template")
def download_template(current_user: PlacementOfficerUser) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(TEMPLATE_COLUMNS)
    writer.writerow(
        [
            "Asha Rao",
            "1RV21CS001",
            "CSE",
            "Software Engineer",
            "12",
            "2026-01-15",
            "Selected",
        ]
    )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="placementsync_import_template.csv"'
        },
    )


@router.post("/csv", summary="Import placement records from a CSV file")
def bulk_import_csv(
    current_user: PlacementOfficerUser,
    file: UploadFile = File(...),
    company_name: str = Query(..., min_length=1),
    status_value: str = Query("Selected", alias="status"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Import approved register records from CSV.

    The officer uploading the file is the human approval step, so imported rows
    are stored as approved and audit logged.
    """
    payload = file.file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File must be 5 MB or smaller",
        )
    if not payload.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        result = bulk_import_from_csv(db, payload, company_name, status_value)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Bulk CSV import failed")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read CSV file: {exc}",
        ) from exc

    _audit(
        db,
        current_user.username,
        {
            "source": "csv",
            "company": company_name,
            "imported": result["imported"],
            "skipped_duplicates": result["skipped_duplicates"],
        },
    )
    logger.info(
        "Bulk CSV import by %s: %s imported, %s skipped",
        current_user.username,
        result["imported"],
        result["skipped_duplicates"],
    )
    return result


@router.post("/excel", summary="Import placement records from an Excel file")
def bulk_import_excel(
    current_user: PlacementOfficerUser,
    file: UploadFile = File(...),
    company_name: str = Query(..., min_length=1),
    status_value: str = Query("Selected", alias="status"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    payload = file.file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File must be 5 MB or smaller",
        )

    try:
        result = bulk_import_from_excel(db, payload, company_name, status_value)
    except Exception as exc:
        logger.exception("Bulk Excel import failed")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read Excel file: {exc}",
        ) from exc

    _audit(
        db,
        current_user.username,
        {
            "source": "excel",
            "company": company_name,
            "imported": result["imported"],
            "skipped_duplicates": result["skipped_duplicates"],
        },
    )
    return result
