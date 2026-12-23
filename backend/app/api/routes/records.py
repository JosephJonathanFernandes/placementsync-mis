"""Placement record routes (Phase 1 + Phase 7 auth)."""

from __future__ import annotations

import json
import re
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.models.company import Company
from app.models.extraction_result import ExtractionResult
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.schemas.offer import OfferStatusResponse, OfferStatusUpdate
from app.schemas.placement_record import (
    PlacementRecordCorrection,
    PlacementRecordOut,
    PlacementRecordWithDetails,
)
from app.services.drive_eligibility import as_utc
from app.services.notification_service.store import notify_student
from app.services.offer_policy import OFFER_STATUSES, apply_offer_status
from app.services.student_link import find_portal_student

router = APIRouter(prefix="/api/records", tags=["records"])


@router.get(
    "",
    response_model=list[PlacementRecordWithDetails],
    summary="List approved placement records (auth required)",
)
def list_records(
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
    company: str | None = Query(None),
    branch: str | None = Query(None),
    status: str | None = Query(None),
    offer_status: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[PlacementRecordWithDetails]:
    query = (
        db.query(PlacementRecord)
        .options(
            joinedload(PlacementRecord.student),
            joinedload(PlacementRecord.company),
        )
        .filter(PlacementRecord.approval_status == "approved")
    )
    if company:
        query = query.join(PlacementRecord.company).filter(
            Company.name.ilike(f"%{company}%")
        )
    if branch:
        query = query.join(PlacementRecord.student).filter(
            Student.branch.ilike(f"%{branch}%")
        )
    if status:
        query = query.filter(PlacementRecord.status == status)
    if offer_status:
        query = query.filter(
            PlacementRecord.offer_status == offer_status.strip().lower()
        )

    records = (
        query.order_by(PlacementRecord.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_to_with_details(r) for r in records]


@router.get(
    "/stats",
    summary="Dashboard statistics with breakdowns (auth required)",
)
def stats(
    current_user: CurrentUser,
    company: str | None = Query(None),
    branch: str | None = Query(None),
    status: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Return dashboard statistics with optional filters."""
    base = db.query(PlacementRecord).filter(
        PlacementRecord.approval_status == "approved"
    )

    if company:
        base = base.join(PlacementRecord.company).filter(
            Company.name.ilike(f"%{company}%")
        )
    if branch:
        base = base.join(PlacementRecord.student).filter(
            Student.branch.ilike(f"%{branch}%")
        )
    if status:
        base = base.filter(PlacementRecord.status == status)
    if date_from:
        try:
            df = datetime.fromisoformat(date_from)
            base = base.filter(PlacementRecord.selection_date >= df)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.fromisoformat(date_to)
            base = base.filter(PlacementRecord.selection_date <= dt)
        except ValueError:
            pass

    total_records = base.count()
    unique_students = (
        base.with_entities(PlacementRecord.student_id).distinct().count()
    )
    total_companies = db.query(Company).count()
    pending_reviews = (
        db.query(ExtractionResult)
        .filter(ExtractionResult.review_status == "pending")
        .count()
    )

    branch_rows = (
        db.query(Student.branch, func.count(PlacementRecord.id))
        .join(PlacementRecord, PlacementRecord.student_id == Student.id)
        .filter(PlacementRecord.approval_status == "approved")
        .group_by(Student.branch)
        .all()
    )
    branch_stats = [
        {"branch": b or "Unknown", "count": int(c)}
        for b, c in branch_rows
    ]

    company_rows = (
        db.query(Company.name, func.count(PlacementRecord.id))
        .join(PlacementRecord, PlacementRecord.company_id == Company.id)
        .filter(PlacementRecord.approval_status == "approved")
        .group_by(Company.name)
        .all()
    )
    company_stats = [
        {"company": c, "count": int(n)}
        for c, n in company_rows
    ]

    package_rows = base.with_entities(PlacementRecord.package).all()
    packages: list[float] = []
    package_histogram: dict[str, int] = {}
    for (pkg,) in package_rows:
        if not pkg:
            continue
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(pkg))
        if m:
            val = float(m.group(1))
            packages.append(val)
            if val < 6:
                bucket = "0-6 LPA"
            elif val < 10:
                bucket = "6-10 LPA"
            elif val < 15:
                bucket = "10-15 LPA"
            elif val < 20:
                bucket = "15-20 LPA"
            else:
                bucket = "20+ LPA"
            package_histogram[bucket] = package_histogram.get(bucket, 0) + 1

    highest_package = max(packages) if packages else None
    average_package = (
        round(sum(packages) / len(packages), 2) if packages else None
    )

    package_distribution = [
        {"range": k, "count": v}
        for k, v in sorted(package_histogram.items())
    ]

    return {
        "total_selected_students": total_records,
        "total_unique_placed_students": unique_students,
        "total_companies": total_companies,
        "pending_email_reviews": pending_reviews,
        "highest_package": highest_package,
        "average_package": average_package,
        "branch_statistics": branch_stats,
        "company_statistics": company_stats,
        "package_distribution": package_distribution,
    }


@router.patch(
    "/{record_id}/offer-status",
    response_model=OfferStatusResponse,
    summary="Update an offer's lifecycle status (placement officer only)",
)
def update_offer_status(
    current_user: PlacementOfficerUser,
    record_id: int,
    payload: OfferStatusUpdate,
    db: Session = Depends(get_db),
) -> OfferStatusResponse:
    """Move an approved offer through offered/accepted/declined/joined/revoked.

    Officers may override anything, including a student's earlier response;
    every change is written to the audit log.
    """
    record = (
        db.query(PlacementRecord)
        .options(joinedload(PlacementRecord.company))
        .filter(PlacementRecord.id == record_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Placement record not found")
    if record.approval_status != "approved":
        raise HTTPException(
            status_code=400,
            detail="Offer status can only be set on an approved placement record",
        )

    normalised = (payload.offer_status or "").strip().lower()
    if normalised not in OFFER_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"offer_status must be one of: {', '.join(OFFER_STATUSES)}",
        )

    kwargs: dict = {}
    if "offer_deadline" in payload.model_fields_set:
        kwargs["offer_deadline"] = payload.offer_deadline
    if "joining_date" in payload.model_fields_set:
        kwargs["joining_date"] = payload.joining_date
    note = (
        payload.note
        if "note" in payload.model_fields_set
        else record.offer_status_note
    )

    apply_offer_status(
        db,
        record,
        status=normalised,
        actor=current_user.username,
        note=note,
        **kwargs,
    )
    db.commit()
    db.refresh(record)

    logger.info(
        "Offer %s status set to %s by %s",
        record_id,
        normalised,
        current_user.username,
    )
    return OfferStatusResponse(
        id=record.id,
        company_name=record.company.name if record.company else None,
        job_role=record.job_role,
        package=record.package,
        approval_status=record.approval_status,
        offer_status=record.offer_status,
        offer_deadline=record.offer_deadline,
        joining_date=record.joining_date,
        offer_status_note=record.offer_status_note,
        offer_status_updated_at=record.offer_status_updated_at,
        offer_status_updated_by=record.offer_status_updated_by,
    )


def _correction_display(value: object) -> str:
    """Human-readable value for the student notification message."""
    if value is None:
        return "not set"
    if isinstance(value, datetime):
        return as_utc(value).date().isoformat()
    return str(value)


@router.patch(
    "/{record_id}",
    response_model=PlacementRecordWithDetails,
    summary="Correct an approved placement record (placement officer only)",
)
def correct_record(
    current_user: PlacementOfficerUser,
    record_id: int,
    payload: PlacementRecordCorrection,
    db: Session = Depends(get_db),
) -> PlacementRecordWithDetails:
    """Fix a verified register row without changing its approval state.

    Only role, package, selection date and status are editable. Every accepted
    correction writes an audit row with the old and new values (feeding the
    existing hash chain) and notifies the linked portal student. Student and
    company links, offer lifecycle fields, and ``approval_status`` are not
    editable here, so a correction never re-opens the verification gate.
    """
    record = (
        db.query(PlacementRecord)
        .options(
            joinedload(PlacementRecord.student),
            joinedload(PlacementRecord.company),
        )
        .filter(PlacementRecord.id == record_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Placement record not found")
    if record.approval_status != "approved":
        raise HTTPException(
            status_code=400,
            detail="Only approved placement records can be corrected",
        )

    editable = ("job_role", "package", "selection_date", "status")
    provided = [field for field in payload.model_fields_set if field in editable]
    if not provided:
        raise HTTPException(status_code=400, detail="No fields to update")

    old_values: dict[str, object] = {}
    new_values: dict[str, object] = {}
    record_values: dict[str, object] = {}
    for field in provided:
        value = getattr(payload, field)
        old_value = getattr(record, field)

        if field == "selection_date":
            if value is None:
                if old_value is None:
                    continue
            elif old_value is not None and as_utc(value) == as_utc(old_value):
                continue
        else:
            if isinstance(value, str):
                value = value.strip()
            if field == "status":
                if not value:
                    raise HTTPException(
                        status_code=400, detail="status cannot be blank"
                    )
            elif value == "":
                # Empty optional text means "clear this field".
                value = None
            if value == old_value:
                continue

        old_values[field] = (
            old_value.isoformat() if isinstance(old_value, datetime) else old_value
        )
        new_values[field] = (
            value.isoformat() if isinstance(value, datetime) else value
        )
        record_values[field] = value

    if not new_values:
        raise HTTPException(status_code=400, detail="No changes to save")

    if "job_role" in record_values and record_values["job_role"] is not None:
        conflict = (
            db.query(PlacementRecord)
            .filter(
                PlacementRecord.student_id == record.student_id,
                PlacementRecord.company_id == record.company_id,
                PlacementRecord.id != record.id,
                PlacementRecord.job_role == record_values["job_role"],
            )
            .first()
        )
        if conflict is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Another placement record already exists for this student "
                    "at this company with the same role"
                ),
            )

    for field, value in record_values.items():
        setattr(record, field, value)

    db.add(
        AuditLog(
            table_name="placement_records",
            record_id=record.id,
            action="correct",
            old_values=json.dumps(old_values),
            new_values=json.dumps(new_values),
            changed_by=current_user.username,
        )
    )

    company_name = record.company.name if record.company else "your company"
    portal_student = (
        find_portal_student(db, record.student) if record.student else None
    )
    if portal_student is not None:
        labels = {
            "job_role": "role",
            "package": "package",
            "selection_date": "selection date",
            "status": "status",
        }
        parts = [
            f"{labels[field]} {_correction_display(record_values[field])}"
            for field in new_values
        ]
        notify_student(
            db,
            student_id=portal_student.id,
            category="verification",
            event_type="record_corrected",
            title=f"Placement record updated: {company_name}",
            message=(
                f"The placement office corrected your record at {company_name}: "
                + ", ".join(parts)
                + "."
            ),
            link="/student",
        )

    db.commit()
    db.refresh(record)
    logger.info(
        "Placement record %s corrected by %s: %s",
        record.id,
        current_user.username,
        ", ".join(new_values),
    )
    return _to_with_details(record)


@router.get(
    "/{record_id}",
    response_model=PlacementRecordWithDetails,
    summary="Get a placement record by ID (auth required)",
)
def get_record(
    current_user: CurrentUser,
    record_id: int,
    db: Session = Depends(get_db),
):
    record = (
        db.query(PlacementRecord)
        .options(
            joinedload(PlacementRecord.student),
            joinedload(PlacementRecord.company),
        )
        .filter(PlacementRecord.id == record_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Placement record not found")
    return _to_with_details(record)


def _to_with_details(record: PlacementRecord) -> PlacementRecordWithDetails:
    return PlacementRecordWithDetails(
        id=record.id,
        student_id=record.student_id,
        company_id=record.company_id,
        job_role=record.job_role,
        package=record.package,
        selection_date=record.selection_date,
        status=record.status,
        approval_status=record.approval_status,
        email_id=record.email_id,
        extraction_result_id=record.extraction_result_id,
        approved_at=record.approved_at,
        approved_by=record.approved_by,
        offer_status=record.offer_status,
        offer_deadline=record.offer_deadline,
        joining_date=record.joining_date,
        offer_status_note=record.offer_status_note,
        offer_status_updated_at=record.offer_status_updated_at,
        offer_status_updated_by=record.offer_status_updated_by,
        created_at=record.created_at,
        updated_at=record.updated_at,
        student_name=record.student.name if record.student else None,
        student_registration_number=(
            record.student.registration_number if record.student else None
        ),
        student_branch=record.student.branch if record.student else None,
        company_name=record.company.name if record.company else None,
    )
