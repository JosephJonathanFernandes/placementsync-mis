"""Student roster import and maintenance (Phase 23).

The register (``students`` + ``placement_records``) grew organically from email
extraction, so it knows a name and sometimes a branch. A placement office needs
a real roster: registration number, contact details, CGPA, backlogs, batch.

This service imports that roster from CSV/XLSX and upserts by registration
number. Two rules keep it safe to run repeatedly:

* a blank cell never erases existing data — only supplied values are written;
* ``dry_run=True`` reports exactly what would change and rolls back, so an
  officer can inspect a file before it touches the register.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.models.student_user import StudentUser

ROSTER_COLUMN_ALIASES: dict[str, set[str]] = {
    "name": {"name", "student_name", "student", "full_name", "candidate_name"},
    "registration_number": {
        "registration_number",
        "registration_no",
        "reg_no",
        "reg_number",
        "roll_number",
        "roll_no",
        "usn",
        "prn",
    },
    "branch": {"branch", "department", "dept", "stream", "programme", "program"},
    "email": {"email", "email_address", "email_id", "mail", "student_email", "college_email"},
    "phone": {
        "phone",
        "phone_number",
        "mobile",
        "mobile_number",
        "contact",
        "contact_number",
        "whatsapp",
    },
    "cgpa": {"cgpa", "gpa", "current_cgpa"},
    "backlogs": {"backlogs", "active_backlogs", "arrears", "backlog_count", "standing_arrears"},
    "academic_year": {
        "academic_year",
        "batch",
        "year",
        "graduation_year",
        "passing_year",
        "passout_year",
    },
    "is_active": {"is_active", "active", "enrolled", "currently_enrolled"},
}

TEMPLATE_COLUMNS = [
    "name",
    "registration_number",
    "branch",
    "email",
    "phone",
    "cgpa",
    "backlogs",
    "academic_year",
    "is_active",
]

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TRUE_VALUES = {"true", "yes", "y", "1", "active", "enrolled", "current"}
_FALSE_VALUES = {"false", "no", "n", "0", "inactive", "graduated", "passed_out", "alumni"}


def is_valid_email(value: str) -> bool:
    """Cheap format check. Real verification is the portal's job."""
    return bool(_EMAIL_PATTERN.match(value))


def _normalise_header(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (header or "").strip().lower()).strip("_")


def _map_columns(headers: list[str]) -> dict[str, str]:
    normalised = {_normalise_header(header): header for header in headers}
    mapping: dict[str, str] = {}
    for field, aliases in ROSTER_COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalised:
                mapping[field] = normalised[alias]
                break
    return mapping


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null"}:
        return None
    return text


def _parse_cgpa(value: Any) -> tuple[float | None, str | None]:
    text = _clean(value)
    if text is None:
        return None, None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None, f"could not read CGPA {text!r}"
    if not 0 <= number <= 10:
        return None, f"CGPA {text!r} is outside 0-10"
    return round(number, 2), None


def _parse_backlogs(value: Any) -> tuple[int | None, str | None]:
    text = _clean(value)
    if text is None:
        return None, None
    try:
        number = int(float(text))
    except (TypeError, ValueError):
        return None, f"could not read backlogs {text!r}"
    if number < 0:
        return None, f"backlogs {text!r} cannot be negative"
    return number, None


def _parse_active(value: Any) -> tuple[bool | None, str | None]:
    if value is None:
        return None, None
    if isinstance(value, bool):
        return value, None
    text = _clean(value)
    if text is None:
        return None, None
    lowered = text.lower()
    if lowered in _TRUE_VALUES:
        return True, None
    if lowered in _FALSE_VALUES:
        return False, None
    return None, f"could not read active status {text!r}"


def _read_rows(payload: bytes, filename: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Return (rows, headers) from a CSV or XLSX upload."""
    if not payload.strip():
        raise ValueError("The uploaded file is empty")

    lowered = (filename or "").lower()
    if lowered.endswith(".xls") and not lowered.endswith(".xlsx"):
        raise ValueError("Legacy .xls files are not supported; save the roster as .xlsx or .csv")

    if lowered.endswith((".xlsx", ".xlsm")) or payload[:2] == b"PK":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - dependency is pinned
            raise ValueError("openpyxl is required to read Excel files") from exc

        workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.iter_rows(values_only=True))
        if not values:
            return [], []
        headers = [str(cell) if cell is not None else "" for cell in values[0]]
        rows = [
            dict(zip(headers, row))
            for row in values[1:]
            if any(cell is not None and str(cell).strip() for cell in row)
        ]
        return rows, headers

    text = payload.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    rows = [dict(row) for row in reader]
    return rows, list(reader.fieldnames or [])


def roster_template_csv() -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(TEMPLATE_COLUMNS)
    writer.writerow(
        [
            "Asha Rao",
            "1RV21CS001",
            "CSE",
            "asha.rao@college.edu",
            "9876543210",
            "8.7",
            "0",
            "2025-26",
            "true",
        ]
    )
    return buffer.getvalue()


def _serialise_student(student: Student, placement_count: int = 0) -> dict[str, Any]:
    return {
        "id": student.id,
        "name": student.name,
        "registration_number": student.registration_number,
        "branch": student.branch,
        "email": student.email,
        "phone": student.phone,
        "cgpa": student.cgpa,
        "backlogs": student.backlogs,
        "academic_year": student.academic_year,
        "is_active": student.is_active,
        "placement_count": placement_count,
        "created_at": student.created_at,
        "updated_at": student.updated_at,
    }


class RosterService:
    @staticmethod
    def import_roster(
        db: Session,
        payload: bytes,
        filename: str = "",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        rows, headers = _read_rows(payload, filename)
        mapping = _map_columns(headers)

        result: dict[str, Any] = {
            "dry_run": dry_run,
            "total_rows": len(rows),
            "created": 0,
            "updated": 0,
            "unchanged": 0,
            "skipped": 0,
            "errors": [],
            "preview": [],
            "preview_truncated": False,
        }

        if "registration_number" not in mapping:
            result["errors"].append(
                "Could not find a registration number column. Expected one of: "
                + ", ".join(sorted(ROSTER_COLUMN_ALIASES["registration_number"]))
            )
            return result

        seen: set[str] = set()

        for index, row in enumerate(rows, start=2):  # row 1 is the header
            registration = _clean(row.get(mapping["registration_number"]))
            if not registration:
                result["errors"].append(f"Row {index}: missing registration number")
                result["skipped"] += 1
                continue
            if registration in seen:
                result["errors"].append(
                    f"Row {index}: duplicate registration number {registration} in this file"
                )
                result["skipped"] += 1
                continue
            seen.add(registration)

            name = _clean(row.get(mapping["name"])) if "name" in mapping else None
            branch = _clean(row.get(mapping["branch"])) if "branch" in mapping else None
            email = _clean(row.get(mapping["email"])) if "email" in mapping else None
            phone = _clean(row.get(mapping["phone"])) if "phone" in mapping else None
            academic_year = (
                _clean(row.get(mapping["academic_year"]))
                if "academic_year" in mapping
                else None
            )

            cgpa, cgpa_error = (
                _parse_cgpa(row.get(mapping["cgpa"])) if "cgpa" in mapping else (None, None)
            )
            backlogs, backlogs_error = (
                _parse_backlogs(row.get(mapping["backlogs"]))
                if "backlogs" in mapping
                else (None, None)
            )
            is_active, active_error = (
                _parse_active(row.get(mapping["is_active"]))
                if "is_active" in mapping
                else (None, None)
            )

            for error in (cgpa_error, backlogs_error, active_error):
                if error:
                    result["errors"].append(f"Row {index}: {error}")

            if email is not None and not is_valid_email(email):
                result["errors"].append(f"Row {index}: invalid email {email!r}, ignored")
                email = None

            existing = (
                db.query(Student)
                .filter(Student.registration_number == registration)
                .first()
            )

            if existing is None:
                if not name:
                    result["errors"].append(f"Row {index}: missing student name")
                    result["skipped"] += 1
                    continue
                student = Student(
                    name=name,
                    registration_number=registration,
                    branch=branch,
                    email=email,
                    phone=phone,
                    cgpa=cgpa,
                    backlogs=backlogs,
                    academic_year=academic_year,
                    is_active=True if is_active is None else is_active,
                )
                db.add(student)
                result["created"] += 1
                result["preview"].append(
                    {
                        "row": index,
                        "action": "create",
                        "registration_number": registration,
                        "name": name,
                        "branch": branch,
                        "changed_fields": [
                            field
                            for field, value in (
                                ("name", name),
                                ("branch", branch),
                                ("email", email),
                                ("phone", phone),
                                ("cgpa", cgpa),
                                ("backlogs", backlogs),
                                ("academic_year", academic_year),
                                ("is_active", is_active),
                            )
                            if value is not None
                        ],
                    }
                )
                continue

            changed: list[str] = []
            if name and name != existing.name:
                existing.name = name
                changed.append("name")
            for field, value in (
                ("branch", branch),
                ("email", email),
                ("phone", phone),
                ("cgpa", cgpa),
                ("backlogs", backlogs),
                ("academic_year", academic_year),
                ("is_active", is_active),
            ):
                if value is not None and getattr(existing, field) != value:
                    setattr(existing, field, value)
                    changed.append(field)

            if changed:
                result["updated"] += 1
                action = "update"
            else:
                result["unchanged"] += 1
                action = "unchanged"

            result["preview"].append(
                {
                    "row": index,
                    "action": action,
                    "registration_number": registration,
                    "name": existing.name,
                    "branch": existing.branch,
                    "changed_fields": changed,
                }
            )

        if dry_run:
            # Nothing in this request has been written yet, so rolling back is
            # safe and guarantees a preview cannot mutate the roster.
            db.rollback()
        else:
            db.commit()

        logger.info(
            "Roster import (%s) by file %s: %s created, %s updated, %s unchanged, %s skipped",
            "dry run" if dry_run else "committed",
            filename or "upload",
            result["created"],
            result["updated"],
            result["unchanged"],
            result["skipped"],
        )

        if len(result["preview"]) > 50:
            result["preview"] = result["preview"][:50]
            result["preview_truncated"] = True
        return result

    @staticmethod
    def list_roster(
        db: Session,
        search: str | None = None,
        branch: str | None = None,
        academic_year: str | None = None,
        is_active: bool | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], int]:
        query = db.query(Student)

        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Student.name.ilike(pattern),
                    Student.registration_number.ilike(pattern),
                    Student.email.ilike(pattern),
                    Student.phone.ilike(pattern),
                    Student.branch.ilike(pattern),
                )
            )
        if branch:
            query = query.filter(Student.branch.ilike(f"%{branch.strip()}%"))
        if academic_year:
            query = query.filter(Student.academic_year == academic_year)
        if is_active is not None:
            query = query.filter(Student.is_active.is_(is_active))

        total = query.count()
        students = (
            query.order_by(Student.name.asc(), Student.id.asc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        counts: dict[int, int] = {}
        if students:
            rows = (
                db.query(PlacementRecord.student_id, func.count(PlacementRecord.id))
                .filter(
                    PlacementRecord.student_id.in_([student.id for student in students]),
                    PlacementRecord.approval_status == "approved",
                )
                .group_by(PlacementRecord.student_id)
                .all()
            )
            counts = {student_id: int(count) for student_id, count in rows}

        return (
            [_serialise_student(student, counts.get(student.id, 0)) for student in students],
            total,
        )

    @staticmethod
    def get_detail(db: Session, student_id: int) -> dict[str, Any] | None:
        student = db.query(Student).filter(Student.id == student_id).first()
        if student is None:
            return None

        records = (
            db.query(PlacementRecord)
            .filter(PlacementRecord.student_id == student_id)
            .order_by(PlacementRecord.id.desc())
            .all()
        )

        portal = None
        if student.registration_number or student.email:
            portal = (
                db.query(StudentUser)
                .filter(
                    or_(
                        StudentUser.roll_number == student.registration_number,
                        StudentUser.email == student.email,
                    )
                )
                .first()
            )

        detail = _serialise_student(
            student,
            sum(1 for record in records if record.approval_status == "approved"),
        )
        detail["placements"] = [
            {
                "id": record.id,
                "company_name": record.company.name if record.company else None,
                "job_role": record.job_role,
                "package": record.package,
                "selection_date": record.selection_date,
                "status": record.status,
                "approval_status": record.approval_status,
                "approved_by": record.approved_by,
                "offer_status": record.offer_status,
                "offer_deadline": record.offer_deadline,
                "joining_date": record.joining_date,
                "offer_status_note": record.offer_status_note,
                "created_at": record.created_at,
            }
            for record in records
        ]
        detail["has_portal_account"] = portal is not None
        detail["portal_verified"] = portal.is_verified if portal else None
        return detail


def import_roster(
    db: Session, payload: bytes, filename: str = "", dry_run: bool = False
) -> dict[str, Any]:
    return RosterService.import_roster(db, payload, filename, dry_run)


def list_roster(db: Session, **kwargs: Any) -> tuple[list[dict[str, Any]], int]:
    return RosterService.list_roster(db, **kwargs)


def get_student_detail(db: Session, student_id: int) -> dict[str, Any] | None:
    return RosterService.get_detail(db, student_id)
