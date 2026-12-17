"""Student roster API (Phase 23).

Endpoints:
    GET   /api/students                 - Search / list the roster
    GET   /api/students/template        - Download a CSV roster template
    POST  /api/students/import          - Import CSV/XLSX (dry_run preview supported)
    GET   /api/students/{student_id}    - Master data plus placement history
    PUT   /api/students/{student_id}    - Officer edit of master data
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi import status as http_status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.models.student import Student
from app.schemas.student import (
    StudentDetailOut,
    StudentRosterPage,
    StudentRosterUpdate,
)
from app.services.roster_service import (
    MAX_UPLOAD_BYTES,
    get_student_detail,
    import_roster,
    is_valid_email,
    list_roster,
    roster_template_csv,
)

router = APIRouter(prefix="/api/students", tags=["students"])


@router.get("/template", summary="Download a CSV roster import template")
def download_roster_template(current_user: CurrentUser) -> Response:
    return Response(
        content=roster_template_csv(),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="placementsync_roster_template.csv"'
        },
    )


@router.post("/import", summary="Import students from CSV or Excel (officer only)")
def import_students(
    current_user: PlacementOfficerUser,
    file: UploadFile = File(...),
    dry_run: bool = Query(False, description="Preview changes without writing them"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Upsert the roster by registration number.

    ``dry_run=true`` returns the same preview and counts but rolls the session
    back, so a file can be checked before it changes anything.
    """
    payload = file.file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File must be 5 MB or smaller",
        )

    try:
        result = import_roster(
            db,
            payload,
            filename=file.filename or "",
            dry_run=dry_run,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Roster import failed")
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read roster file: {exc}",
        ) from exc

    if not dry_run:
        db.add(
            AuditLog(
                table_name="students",
                action="roster_import",
                new_values=json.dumps(
                    {
                        "source": file.filename,
                        "created": result["created"],
                        "updated": result["updated"],
                        "unchanged": result["unchanged"],
                        "skipped": result["skipped"],
                        "total_rows": result["total_rows"],
                    }
                ),
                changed_by=current_user.username,
            )
        )
        db.commit()

    logger.info(
        "Roster import by %s (%s): %s created, %s updated",
        current_user.username,
        "dry run" if dry_run else "committed",
        result["created"],
        result["updated"],
    )
    return result


@router.get(
    "",
    response_model=StudentRosterPage,
    summary="List and search the student roster",
)
def list_students(
    current_user: CurrentUser,
    search: str | None = Query(None, description="Name, registration number, email, phone or branch"),
    branch: str | None = Query(None),
    academic_year: str | None = Query(None),
    is_active: bool | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> StudentRosterPage:
    items, total = list_roster(
        db,
        search=search,
        branch=branch,
        academic_year=academic_year,
        is_active=is_active,
        skip=skip,
        limit=limit,
    )
    return StudentRosterPage(total=total, items=items)


@router.get(
    "/{student_id}",
    response_model=StudentDetailOut,
    summary="Student master data and placement history",
)
def get_student(
    current_user: CurrentUser,
    student_id: int,
    db: Session = Depends(get_db),
) -> StudentDetailOut:
    detail = get_student_detail(db, student_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Student not found")
    return StudentDetailOut.model_validate(detail)


@router.put(
    "/{student_id}",
    response_model=StudentDetailOut,
    summary="Update student master data (officer only)",
)
def update_student(
    current_user: PlacementOfficerUser,
    student_id: int,
    payload: StudentRosterUpdate,
    db: Session = Depends(get_db),
) -> StudentDetailOut:
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")

    changes = payload.model_dump(exclude_unset=True)

    if "is_active" in changes and changes["is_active"] is None:
        raise HTTPException(status_code=422, detail="is_active cannot be null")

    if "name" in changes and not (changes["name"] or "").strip():
        raise HTTPException(status_code=422, detail="name cannot be empty")

    # Empty strings from a form clear the field instead of storing "".
    for field in ("branch", "email", "phone", "academic_year"):
        if field in changes and isinstance(changes[field], str):
            changes[field] = changes[field].strip() or None

    if changes.get("email") and not is_valid_email(changes["email"]):
        raise HTTPException(status_code=422, detail="email is not a valid address")

    old_values = {field: getattr(student, field) for field in changes}
    for field, value in changes.items():
        setattr(student, field, value)

    db.add(
        AuditLog(
            table_name="students",
            record_id=student.id,
            action="update",
            old_values=json.dumps(old_values, default=str),
            new_values=json.dumps(changes, default=str),
            changed_by=current_user.username,
        )
    )
    db.commit()

    logger.info(
        "Student %s updated by %s: %s",
        student.id,
        current_user.username,
        ", ".join(sorted(changes)) or "no fields",
    )
    detail = get_student_detail(db, student.id)
    assert detail is not None
    return StudentDetailOut.model_validate(detail)
