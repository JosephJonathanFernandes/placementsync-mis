"""Drive eligibility rules shared by applications and deadline reminders.

Phase 26 moved these checks out of ``api/routes/drive.py`` so the reminder
scanner can reuse exactly the same branch, academic-year and CGPA rules when
deciding which students should hear that a drive is closing.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from app.models.drive import PlacementDrive
from app.models.student_user import StudentUser


def parse_cgpa(value: str | None) -> float | None:
    if not value:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(value))
    return float(match.group(1)) if match else None


def split_csv(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip().lower() for item in value.split(",") if item.strip()}


def as_utc(value: datetime) -> datetime:
    """Treat naive timestamps (as SQLite returns them) as UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def check_eligibility(
    drive: PlacementDrive,
    student: StudentUser,
    *,
    now: datetime | None = None,
    enforce_deadline: bool = True,
) -> str | None:
    """Return an error message when the student is not eligible, else None."""
    minimum = parse_cgpa(drive.min_cgpa)
    student_cgpa = parse_cgpa(student.cgpa)
    if minimum is not None and student_cgpa is not None and student_cgpa < minimum:
        return f"Minimum CGPA for this drive is {minimum}"

    branches = split_csv(drive.eligible_branches)
    if branches and (student.branch or "").strip().lower() not in branches:
        return "Your branch is not eligible for this drive"

    years = split_csv(drive.eligible_academic_years)
    if years and (student.academic_year or "").strip().lower() not in years:
        return "Your academic year is not eligible for this drive"

    if enforce_deadline and drive.registration_end is not None:
        deadline = as_utc(drive.registration_end)
        current = as_utc(now) if now is not None else datetime.now(timezone.utc)
        if current > deadline:
            return "Registration for this drive has closed"

    if drive.status in {"completed", "cancelled"}:
        return f"This drive is {drive.status}"
    return None
