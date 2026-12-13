"""Tracking models for Phase 14-15: Eligibility, Alumni, Higher Studies, Entrepreneurship, Government Jobs."""

from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class StudentEligibility(Base, TimestampMixin):
    """Student eligibility tracking (CGPA, backlogs, arrears per semester)."""

    __tablename__ = "student_eligibility"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    cgpa: Mapped[str | None] = mapped_column(String(20), nullable=True)
    total_backlogs: Mapped[str | None] = mapped_column(String(20), nullable=True)
    total_arrears: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    eligibility_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<StudentEligibility(id={self.id}, student={self.student_id}, semester={self.semester})>"


class AlumniTracking(Base, TimestampMixin):
    """Alumni tracking - where are placed students now?"""

    __tablename__ = "alumni_tracking"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    current_company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    current_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    current_package: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    joined_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_still_employed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    promotion_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<AlumniTracking(id={self.id}, student={self.student_id}, company={self.current_company})>"


class HigherStudiesTracking(Base, TimestampMixin):
    """Higher studies tracking - GRE, CAT, GATE, UPSC, etc."""

    __tablename__ = "higher_studies_tracking"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_name: Mapped[str] = mapped_column(String(100), nullable=False)  # GRE, CAT, GATE, UPSC, etc.
    exam_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score: Mapped[str | None] = mapped_column(String(100), nullable=True)
    percentile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    rank: Mapped[str | None] = mapped_column(String(100), nullable=True)
    university: Mapped[str | None] = mapped_column(String(255), nullable=True)
    course: Mapped[str | None] = mapped_column(String(255), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_admitted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    admission_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<HigherStudiesTracking(id={self.id}, student={self.student_id}, exam={self.exam_name})>"


class EntrepreneurshipTracking(Base, TimestampMixin):
    """Entrepreneurship tracking - student startups."""

    __tablename__ = "entrepreneurship_tracking"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    startup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    founded_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    funding_amount: Mapped[str | None] = mapped_column(String(100), nullable=True)
    team_size: Mapped[str | None] = mapped_column(String(50), nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<EntrepreneurshipTracking(id={self.id}, student={self.student_id}, startup={self.startup_name})>"


class GovernmentJobTracking(Base, TimestampMixin):
    """Government job tracking - UPSC, SSC, Bank, Railways, Defense."""

    __tablename__ = "government_job_tracking"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_name: Mapped[str] = mapped_column(String(100), nullable=False)  # UPSC, SSC, Bank, Railways, etc.
    exam_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score: Mapped[str | None] = mapped_column(String(100), nullable=True)
    rank: Mapped[str | None] = mapped_column(String(100), nullable=True)
    post: Mapped[str | None] = mapped_column(String(255), nullable=True)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=None)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    joining_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser")

    def __repr__(self) -> str:
        return f"<GovernmentJobTracking(id={self.id}, student={self.student_id}, exam={self.exam_name})>"
