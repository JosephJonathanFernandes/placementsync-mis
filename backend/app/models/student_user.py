"""Student model for self-service portal (Phase 11)."""

from sqlalchemy import Boolean, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class StudentUser(Base, TimestampMixin):
    """Student account for self-service placement portal."""

    __tablename__ = "student_users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    roll_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    branch: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    academic_year: Mapped[str] = mapped_column(String(50), nullable=True)
    cgpa: Mapped[str] = mapped_column(String(20), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    placements: Mapped[list["StudentPlacementRecord"]] = relationship(
        "StudentPlacementRecord", back_populates="student", cascade="all, delete-orphan"
    )
    offer_letters: Mapped[list["OfferLetter"]] = relationship(
        "OfferLetter", back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<StudentUser(id={self.id}, name={self.name!r}, roll={self.roll_number!r})>"


class StudentPlacementRecord(Base, TimestampMixin):
    """Student's self-reported placement record."""

    __tablename__ = "student_placement_records"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    job_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    package: Mapped[str | None] = mapped_column(String(100), nullable=True)
    selection_date: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="applied")  # applied, interviewed, selected, offered, joined, rejected
    offer_letter_uploaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    offer_letter_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_self_reported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser", back_populates="placements")

    def __repr__(self) -> str:
        return f"<StudentPlacementRecord(id={self.id}, student={self.student_id}, company={self.company_name})>"


class OfferLetter(Base, TimestampMixin):
    """Offer letter document uploaded by student."""

    __tablename__ = "offer_letters"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    verification_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verified_at: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentUser"] = relationship("StudentUser", back_populates="offer_letters")

    def __repr__(self) -> str:
        return f"<OfferLetter(id={self.id}, student={self.student_id}, company={self.company_name})>"
