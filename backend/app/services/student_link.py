"""Link a portal account to its row in the official student register.

The portal (``student_users``) and the register (``students``) are separate
tables, so the link is resolved by registration number rather than a schema
foreign key. Matching normalises case and punctuation because the register is
often filled in from emails ("1rv21cs001" vs "1RV21-CS-001").

Phase 24 moved this out of ``student_portal`` so the drive router and the offer
policy service can reuse exactly the same matching rule.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.models.student import Student
from app.models.student_user import StudentUser


def normalise_registration(value: str | None) -> str:
    """Return a comparison key for a registration number."""
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def find_register_student(db: Session, student_user: StudentUser) -> Student | None:
    """Match a portal account to its row in the official register."""
    target = normalise_registration(student_user.roll_number)
    if not target:
        return None
    candidates = (
        db.query(Student)
        .filter(Student.registration_number.isnot(None))
        .all()
    )
    for candidate in candidates:
        if normalise_registration(candidate.registration_number) == target:
            return candidate
    return None


def find_portal_student(db: Session, register_student: Student) -> StudentUser | None:
    """Match a register row back to an active portal account (Phase 26).

    Used when a placement office action (for example approving a submission)
    should notify the student who owns the record. Returns ``None`` when the
    register row was entered by hand and no portal account matches it.
    """
    target = normalise_registration(register_student.registration_number)
    if not target:
        return None
    candidates = (
        db.query(StudentUser)
        .filter(
            StudentUser.roll_number.isnot(None),
            StudentUser.is_active.is_(True),
        )
        .all()
    )
    for candidate in candidates:
        if normalise_registration(candidate.roll_number) == target:
            return candidate
    return None
