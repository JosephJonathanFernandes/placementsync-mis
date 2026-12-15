"""Bulk import service for CSV and Excel placement data (Phase 21).

The import is deliberately strict and idempotent:

* header names are normalised, so "Reg. No", "reg_no" and "Registration Number"
  all map to the same field;
* rows without a student name are reported, not silently dropped;
* duplicate (student, company, role) rows are skipped instead of producing a
  database error;
* every imported row goes straight to the register as ``approved`` because an
  officer is uploading it explicitly, and the action is audit logged by the
  route.

Expected columns (aliases in brackets):
    student_name (name), registration_number (roll_number, reg_no), branch,
    job_role (role), package (ctc), selection_date (date), status
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any

from dateutil.parser import isoparse

from app.core.logging import logger
from app.models.company import Company
from app.models.placement_record import PlacementRecord
from app.models.student import Student

COLUMN_ALIASES: dict[str, set[str]] = {
    "student_name": {"student_name", "student", "name", "candidate", "candidate_name"},
    "registration_number": {
        "registration_number",
        "registration_no",
        "reg_no",
        "reg_number",
        "roll_number",
        "roll_no",
        "usn",
    },
    "branch": {"branch", "department", "dept", "stream"},
    "job_role": {"job_role", "role", "designation", "position"},
    "package": {"package", "ctc", "salary", "package_lpa", "ctc_lpa"},
    "selection_date": {"selection_date", "date", "selection", "offer_date"},
    "status": {"status", "result"},
}


def _normalise_header(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (header or "").strip().lower()).strip("_")


def _map_columns(headers: list[str]) -> dict[str, str]:
    """Map normalised aliases back to the actual header in the file."""
    normalised = {_normalise_header(h): h for h in headers}
    mapping: dict[str, str] = {}
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalised:
                mapping[field] = normalised[alias]
                break
    return mapping


def _parse_date(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return isoparse(text)
    except (ValueError, OverflowError):
        pass
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null"}:
        return None
    return text


class BulkImportService:
    """Import placement rows from CSV/Excel data."""

    @staticmethod
    def _import_rows(
        db,
        rows: list[dict[str, Any]],
        headers: list[str],
        default_company: str,
        default_status: str,
    ) -> dict[str, Any]:
        mapping = _map_columns(headers)
        if "student_name" not in mapping:
            return {
                "imported": 0,
                "skipped_duplicates": 0,
                "errors": [
                    "Could not find a student name column. Expected one of: "
                    + ", ".join(sorted(COLUMN_ALIASES["student_name"]))
                ],
                "total": 0,
            }

        imported = 0
        skipped = 0
        errors: list[str] = []
        seen: set[tuple[int, int, str]] = set()

        for index, row in enumerate(rows, start=2):  # row 1 is the header
            name = _clean(row.get(mapping["student_name"]))
            if not name:
                errors.append(f"Row {index}: missing student name")
                continue

            registration = _clean(
                row.get(mapping["registration_number"])
                if "registration_number" in mapping
                else None
            )
            branch = _clean(row.get(mapping["branch"])) if "branch" in mapping else None
            role = _clean(row.get(mapping["job_role"])) if "job_role" in mapping else None
            package = _clean(row.get(mapping["package"])) if "package" in mapping else None
            raw_status = _clean(row.get(mapping["status"])) if "status" in mapping else None
            status_value = raw_status or default_status
            selection_date = (
                _parse_date(row.get(mapping["selection_date"]))
                if "selection_date" in mapping
                else None
            )

            if selection_date is None and "selection_date" in mapping:
                supplied = row.get(mapping["selection_date"])
                if supplied not in (None, ""):
                    errors.append(
                        f"Row {index}: could not read date {supplied!r}, imported without one"
                    )

            student = None
            if registration:
                student = (
                    db.query(Student)
                    .filter(Student.registration_number == registration)
                    .first()
                )
            if student is None:
                student = (
                    db.query(Student)
                    .filter(Student.name == name, Student.registration_number.is_(None))
                    .first()
                )
            if student is None:
                student = Student(
                    name=name,
                    registration_number=registration,
                    branch=branch,
                )
                db.add(student)
                db.flush()
            else:
                # Fill in missing details without overwriting curated data.
                if branch and not student.branch:
                    student.branch = branch
                if registration and not student.registration_number:
                    student.registration_number = registration

            company = (
                db.query(Company).filter(Company.name == default_company).first()
            )
            if company is None:
                company = Company(name=default_company)
                db.add(company)
                db.flush()

            duplicate = (
                db.query(PlacementRecord)
                .filter(
                    PlacementRecord.student_id == student.id,
                    PlacementRecord.company_id == company.id,
                    PlacementRecord.job_role == role,
                )
                .first()
            )
            key = (student.id, company.id, (role or "").strip().lower())
            if duplicate or key in seen:
                skipped += 1
                continue
            seen.add(key)

            db.add(
                PlacementRecord(
                    student_id=student.id,
                    company_id=company.id,
                    job_role=role,
                    package=package,
                    selection_date=selection_date,
                    status=status_value,
                    approval_status="approved",
                )
            )
            imported += 1

        db.commit()

        return {
            "imported": imported,
            "skipped_duplicates": skipped,
            "errors": errors,
            "total": len(rows),
        }

    @staticmethod
    def import_from_csv(
        db,
        csv_data: str | bytes,
        company_name: str,
        status: str = "Selected",
    ) -> dict[str, Any]:
        import csv

        if isinstance(csv_data, bytes):
            csv_data = csv_data.decode("utf-8-sig")

        reader = csv.DictReader(io.StringIO(csv_data))
        rows = [dict(row) for row in reader]
        headers = list(reader.fieldnames or [])
        if not rows:
            return {
                "imported": 0,
                "skipped_duplicates": 0,
                "errors": ["The file has no data rows"],
                "total": 0,
            }
        return BulkImportService._import_rows(
            db, rows, headers, company_name, status
        )

    @staticmethod
    def import_from_excel(
        db,
        excel_data: bytes,
        company_name: str,
        status: str = "Selected",
    ) -> dict[str, Any]:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - dependency is pinned
            raise RuntimeError("openpyxl is required to import Excel files") from exc

        workbook = load_workbook(io.BytesIO(excel_data), read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.iter_rows(values_only=True))
        if not values:
            return {
                "imported": 0,
                "skipped_duplicates": 0,
                "errors": ["The workbook is empty"],
                "total": 0,
            }

        headers = [str(cell) if cell is not None else "" for cell in values[0]]
        rows = [
            dict(zip(headers, row))
            for row in values[1:]
            if any(cell is not None and str(cell).strip() for cell in row)
        ]
        return BulkImportService._import_rows(
            db, rows, headers, company_name, status
        )


def bulk_import_from_csv(
    db, csv_data: str | bytes, company_name: str, status: str = "Selected"
) -> dict[str, Any]:
    return BulkImportService.import_from_csv(db, csv_data, company_name, status)


def bulk_import_from_excel(
    db, excel_data: bytes, company_name: str, status: str = "Selected"
) -> dict[str, Any]:
    return BulkImportService.import_from_excel(db, excel_data, company_name, status)
