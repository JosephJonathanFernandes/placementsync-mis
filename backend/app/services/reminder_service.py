"""Deadline reminder scanner (Phase 26).

Walks approved offers that are still awaiting a student response and drives
whose registration window is closing, then writes deduplicated notifications
for the relevant officers and students:

* Offer response deadlines: 7-day, 3-day, 1-day, due-today and overdue bands.
* Drive registration deadlines: same bands, sent to eligible verified students
  who have not applied yet (overdue drives notify staff only).

The scanner is deterministic and safe to run repeatedly: every reminder has a
``dedupe_key`` that includes the band and recipient, so a second run creates
nothing. It is called by the daily scheduler job, by startup, and by the manual
``POST /api/notifications/reminders/run`` endpoint.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.models.drive import DriveApplication, PlacementDrive
from app.models.placement_record import PlacementRecord
from app.models.student_user import StudentUser
from app.services.drive_eligibility import as_utc, check_eligibility
from app.services.notification_service.store import notify_staff, notify_student
from app.services.student_link import find_portal_student

# Notify when at most this many days remain before the deadline.
REMINDER_LOOKAHEAD_DAYS = 7


def deadline_band(days_left: int) -> tuple[str, str] | None:
    """Map days remaining to a stable band key and a human label.

    Bands are deliberately wider than a single day: a scan that first runs when
    three days remain still produces a useful reminder, and the next (more
    urgent) band produces a new one only when the deadline gets closer.
    """
    if days_left < 0:
        return "overdue", "overdue"
    if days_left == 0:
        return "today", "due today"
    if days_left == 1:
        return "1d", "due tomorrow"
    if days_left <= 3:
        return "3d", f"due in {days_left} days"
    if days_left <= REMINDER_LOOKAHEAD_DAYS:
        return "7d", f"due in {days_left} days"
    return None


def _format_date(value: datetime) -> str:
    return as_utc(value).strftime("%d %b %Y")


def _severity(band: str) -> str:
    return "warning" if band in {"overdue", "today", "1d"} else "info"


def _run_offer_reminders(
    db: Session, as_of: datetime
) -> tuple[int, int, int]:
    """Return ``(total_created, staff_created, student_created)``."""
    records = (
        db.query(PlacementRecord)
        .options(
            joinedload(PlacementRecord.student),
            joinedload(PlacementRecord.company),
        )
        .filter(
            PlacementRecord.approval_status == "approved",
            PlacementRecord.offer_status == "offered",
            PlacementRecord.offer_deadline.isnot(None),
        )
        .all()
    )

    created_total = created_staff = created_student = 0
    for record in records:
        band_info = deadline_band(
            (as_utc(record.offer_deadline).date() - as_of.date()).days
        )
        if band_info is None:
            continue
        band, label = band_info
        deadline_text = _format_date(record.offer_deadline)
        company = record.company.name if record.company else "the company"
        student_name = record.student.name if record.student else "A student"
        role = record.job_role or "the offered role"
        base_key = f"offer-deadline:{record.id}:{band}"
        severity = _severity(band)

        title = f"Offer deadline {label}: {company}"
        staff_notifications = notify_staff(
            db,
            category="offer",
            event_type="offer_deadline_reminder",
            title=title,
            message=(
                f"{student_name} has not responded to the {company} offer "
                f"({role}). Response deadline: {deadline_text} ({label})."
            ),
            link="/offers",
            severity=severity,
            dedupe_key_base=base_key,
        )
        created_staff += len(staff_notifications)

        portal_student = (
            find_portal_student(db, record.student) if record.student else None
        )
        if portal_student is not None:
            notification = notify_student(
                db,
                student_id=portal_student.id,
                category="offer",
                event_type="offer_deadline_reminder",
                title=title,
                message=(
                    f"Your offer from {company} ({role}) is {label}. "
                    f"Accept or decline it in the student portal before "
                    f"{deadline_text}."
                ),
                severity=severity,
                dedupe_key=f"{base_key}:student:{portal_student.id}",
            )
            if notification is not None:
                created_student += 1

    created_total = created_staff + created_student
    return created_total, created_staff, created_student


def _run_drive_reminders(
    db: Session, as_of: datetime
) -> tuple[int, int, int]:
    """Return ``(total_created, staff_created, student_created)``."""
    drives = (
        db.query(PlacementDrive)
        .filter(
            PlacementDrive.registration_end.isnot(None),
            PlacementDrive.status.in_(["scheduled", "ongoing"]),
        )
        .all()
    )

    created_total = created_staff = created_student = 0
    for drive in drives:
        band_info = deadline_band(
            (as_utc(drive.registration_end).date() - as_of.date()).days
        )
        if band_info is None:
            continue
        band, label = band_info
        deadline_text = _format_date(drive.registration_end)
        role = drive.job_role or "the announced role"
        base_key = f"drive-registration:{drive.id}:{band}"
        severity = _severity(band)

        title = f"Drive registration {label}: {drive.company_name}"
        staff_notifications = notify_staff(
            db,
            category="drive",
            event_type="drive_registration_reminder",
            title=title,
            message=(
                f"Registration for the {drive.company_name} drive ({role}) "
                f"{'closed' if band == 'overdue' else 'closes'} on "
                f"{deadline_text} ({label})."
            ),
            link="/drives",
            severity=severity,
            dedupe_key_base=base_key,
        )
        created_staff += len(staff_notifications)

        if band == "overdue":
            # Registration has already closed; only staff need to know.
            continue

        applied_ids = {
            row[0]
            for row in db.query(DriveApplication.student_id)
            .filter(DriveApplication.drive_id == drive.id)
            .all()
        }
        students = (
            db.query(StudentUser)
            .filter(
                StudentUser.is_active.is_(True),
                StudentUser.is_verified.is_(True),
            )
            .all()
        )
        for student in students:
            if student.id in applied_ids:
                continue
            if (
                check_eligibility(
                    drive, student, now=as_of, enforce_deadline=False
                )
                is not None
            ):
                continue
            notification = notify_student(
                db,
                student_id=student.id,
                category="drive",
                event_type="drive_registration_reminder",
                title=title,
                message=(
                    f"Registration for the {drive.company_name} drive "
                    f"({role}) closes on {deadline_text} ({label}). "
                    "Apply from the Drives tab in the student portal."
                ),
                severity=severity,
                dedupe_key=f"{base_key}:student:{student.id}",
            )
            if notification is not None:
                created_student += 1

    created_total = created_staff + created_student
    return created_total, created_staff, created_student


def generate_reminders(
    db: Session, as_of: datetime | None = None
) -> dict[str, Any]:
    """Create any due reminders. The caller commits the session."""
    as_of_utc = as_utc(as_of) if as_of is not None else datetime.now(timezone.utc)

    offer_total, offer_staff, offer_student = _run_offer_reminders(
        db, as_of_utc
    )
    drive_total, drive_staff, drive_student = _run_drive_reminders(
        db, as_of_utc
    )

    return {
        "as_of": as_of_utc.isoformat(),
        "created": offer_total + drive_total,
        "offer_reminders": offer_total,
        "drive_reminders": drive_total,
        "staff_notifications": offer_staff + drive_staff,
        "student_notifications": offer_student + drive_student,
    }
