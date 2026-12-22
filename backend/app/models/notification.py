"""Persistent in-app notifications (Phase 26).

Notifications were previously delivered only over an in-memory WebSocket, so
anything sent while a client was disconnected was lost. This table gives staff
and students a durable inbox: verification outcomes, offer responses, drive
activity and deadline reminders survive reloads and restarts.

A notification belongs to exactly one recipient - either a staff ``User`` or a
portal ``StudentUser`` - which the check constraint enforces. ``dedupe_key`` is
unique so scheduled reminder scans can be re-run safely: the same reminder for
the same recipient is never created twice.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Notification(Base, TimestampMixin):
    """A single inbox entry for a staff member or a portal student."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "(recipient_user_id IS NOT NULL AND recipient_student_id IS NULL) "
            "OR (recipient_user_id IS NULL AND recipient_student_id IS NOT NULL)",
            name="ck_notifications_single_recipient",
        ),
        UniqueConstraint("dedupe_key", name="uq_notifications_dedupe_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recipient_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    recipient_student_id: Mapped[int | None] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # "staff" or "student"; kept alongside the recipient column so list queries
    # and payloads stay explicit about which inbox a row belongs to.
    audience: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    # verification | offer | drive | system
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, default="info", server_default="info"
    )

    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false(), index=True
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dedupe_key: Mapped[str | None] = mapped_column(String(255), nullable=True)

    recipient_user: Mapped["User | None"] = relationship("User")
    recipient_student: Mapped["StudentUser | None"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return (
            f"<Notification(id={self.id}, audience={self.audience!r}, "
            f"event={self.event_type!r}, is_read={self.is_read})>"
        )
