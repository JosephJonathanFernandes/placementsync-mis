"""Placement Drive models (Phase 12)."""

from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class PlacementDrive(Base, TimestampMixin):
    """Placement drive / campus recruitment event."""

    __tablename__ = "placement_drives"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    company_contact_person: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Drive timing
    drive_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registration_start: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registration_end: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Eligibility criteria
    min_cgpa: Mapped[str | None] = mapped_column(String(20), nullable=True)
    max_backlogs: Mapped[str | None] = mapped_column(String(20), nullable=True)
    eligible_branches: Mapped[str | None] = mapped_column(String(255), nullable=True)  # comma-separated
    eligible_academic_years: Mapped[str | None] = mapped_column(String(255), nullable=True)  # comma-separated

    # Job details
    job_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    package_min: Mapped[str | None] = mapped_column(String(100), nullable=True)
    package_max: Mapped[str | None] = mapped_column(String(100), nullable=True)
    job_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_type: Mapped[str | None] = mapped_column(String(50), nullable=False, default="full_time")  # full_time, internship, both

    # Process stages
    has_online_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_group_discussion: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_technical_interview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_hr_interview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_final_round: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Status
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled")  # scheduled, ongoing, completed, cancelled

    # Relationships
    drive_applications: Mapped[list["DriveApplication"]] = relationship(
        "DriveApplication", back_populates="drive", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<PlacementDrive(id={self.id}, company={self.company_name}, date={self.drive_date})>"


class DriveApplication(Base, TimestampMixin):
    """Student application to a placement drive."""

    __tablename__ = "drive_applications"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="applied")  # applied, shortlisted, interviewed, selected, rejected
    applied_at: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)

    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive", back_populates="drive_applications")
    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<DriveApplication(id={self.id}, drive={self.drive_id}, student={self.student_id})>"


class DriveStage(Base, TimestampMixin):
    """Individual selection stage within a drive."""

    __tablename__ = "drive_stages"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage_name: Mapped[str] = mapped_column(String(100), nullable=False)  # online_test, gd, technical, hr, final
    stage_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled")  # scheduled, ongoing, completed

    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")

    def __repr__(self) -> str:
        return f"<DriveStage(id={self.id}, drive={self.drive_id}, stage={self.stage_name})>"
