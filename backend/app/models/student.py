"""Student model (register identity + roster master data)."""

from sqlalchemy import Boolean, Float, Integer, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Student(Base, TimestampMixin):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint(
            "registration_number",
            name="uq_students_registration_number",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    registration_number: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )
    branch: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Roster master data. Imported from the college's student list or edited by
    # an officer; supply-chain / eligibility and the institution report read it.
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    backlogs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    academic_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    placement_records: Mapped[list["PlacementRecord"]] = relationship(
        "PlacementRecord", back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Student(id={self.id}, name={self.name!r})>"
