"""Persist notifications and fan them out to the right inboxes (Phase 26).

The WebSocket helpers in ``service.py`` only reach clients that are connected
at that moment. Everything durable goes through this module: a row is written
to ``notifications`` inside the caller's transaction so the notification commits
with the event that caused it (or not at all).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.student_user import StudentUser
from app.models.user import User

STAFF_ROLES = ("admin", "placement_officer")


def serialize_notification(notification: Notification) -> dict[str, Any]:
    """Return the JSON shape shared by the staff and student inbox endpoints."""
    return {
        "id": notification.id,
        "audience": notification.audience,
        "category": notification.category,
        "event_type": notification.event_type,
        "title": notification.title,
        "message": notification.message,
        "link": notification.link,
        "severity": notification.severity,
        "is_read": notification.is_read,
        "read_at": notification.read_at,
        "created_at": notification.created_at,
    }


def create_notification(
    db: Session,
    *,
    audience: str,
    category: str,
    event_type: str,
    title: str,
    message: str,
    recipient_user_id: int | None = None,
    recipient_student_id: int | None = None,
    link: str | None = None,
    severity: str = "info",
    dedupe_key: str | None = None,
) -> tuple[Notification, bool]:
    """Create one notification, returning ``(row, was_created)``.

    When ``dedupe_key`` already exists the existing row is returned and nothing
    is inserted. The unique constraint is the final guard: a concurrent scan
    that loses the race rolls back only its savepoint and reuses the winner.
    """
    if (recipient_user_id is None) == (recipient_student_id is None):
        raise ValueError(
            "A notification needs exactly one of recipient_user_id or "
            "recipient_student_id"
        )

    if dedupe_key:
        existing = (
            db.query(Notification)
            .filter(Notification.dedupe_key == dedupe_key)
            .first()
        )
        if existing is not None:
            return existing, False

    notification = Notification(
        recipient_user_id=recipient_user_id,
        recipient_student_id=recipient_student_id,
        audience=audience,
        category=category,
        event_type=event_type,
        title=title,
        message=message,
        link=link,
        severity=severity,
        dedupe_key=dedupe_key,
    )

    if not dedupe_key:
        db.add(notification)
        db.flush()
        return notification, True

    savepoint = db.begin_nested()
    try:
        db.add(notification)
        db.flush()
        savepoint.commit()
    except IntegrityError:
        savepoint.rollback()
        existing = (
            db.query(Notification)
            .filter(Notification.dedupe_key == dedupe_key)
            .first()
        )
        if existing is None:
            raise
        return existing, False
    return notification, True


def notify_staff(
    db: Session,
    *,
    category: str,
    event_type: str,
    title: str,
    message: str,
    link: str | None = None,
    severity: str = "info",
    dedupe_key_base: str | None = None,
    exclude_user_id: int | None = None,
) -> list[Notification]:
    """Give every active officer/admin a copy of a notification.

    ``dedupe_key_base`` is suffixed with the user id, so a scheduled reminder
    is deduplicated per recipient rather than globally.
    """
    staff = (
        db.query(User)
        .filter(
            User.is_active.is_(True),
            User.role.in_(STAFF_ROLES),
        )
        .all()
    )
    created: list[Notification] = []
    for user in staff:
        if exclude_user_id is not None and user.id == exclude_user_id:
            continue
        dedupe_key = (
            f"{dedupe_key_base}:user:{user.id}" if dedupe_key_base else None
        )
        notification, was_created = create_notification(
            db,
            audience="staff",
            category=category,
            event_type=event_type,
            title=title,
            message=message,
            link=link,
            severity=severity,
            recipient_user_id=user.id,
            dedupe_key=dedupe_key,
        )
        if was_created:
            created.append(notification)
    return created


def notify_student(
    db: Session,
    *,
    student_id: int,
    category: str,
    event_type: str,
    title: str,
    message: str,
    link: str | None = None,
    severity: str = "info",
    dedupe_key: str | None = None,
) -> Notification | None:
    """Create a notification for a portal student.

    Returns ``None`` when an identical notification already exists.
    """
    student = (
        db.query(StudentUser)
        .filter(StudentUser.id == student_id, StudentUser.is_active.is_(True))
        .first()
    )
    if student is None:
        return None
    notification, was_created = create_notification(
        db,
        audience="student",
        category=category,
        event_type=event_type,
        title=title,
        message=message,
        link=link,
        severity=severity,
        recipient_student_id=student.id,
        dedupe_key=dedupe_key,
    )
    return notification if was_created else None


def mark_read(notification: Notification, when: datetime | None = None) -> None:
    """Mark one notification as read (idempotent)."""
    if notification.is_read:
        return
    notification.is_read = True
    notification.read_at = when or datetime.now(timezone.utc)


def mark_unread(notification: Notification) -> None:
    """Move one notification back to unread (idempotent)."""
    if not notification.is_read:
        return
    notification.is_read = False
    notification.read_at = None
