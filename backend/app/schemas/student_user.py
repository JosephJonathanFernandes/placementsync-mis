"""Student user schemas (Phase 11)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentUserBase(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=2, max_length=255)
    roll_number: str = Field(..., min_length=2, max_length=100)
    branch: str | None = None
    academic_year: str | None = None
    cgpa: str | None = None
    phone: str | None = None


class StudentUserCreate(StudentUserBase):
    password: str = Field(..., min_length=6, max_length=128)


class StudentUserLogin(BaseModel):
    email: EmailStr
    password: str


class StudentUserUpdate(BaseModel):
    name: str | None = None
    branch: str | None = None
    academic_year: str | None = None
    cgpa: str | None = None
    phone: str | None = None
    password: str | None = Field(None, min_length=6, max_length=128)


class StudentUserOut(StudentUserBase):
    id: int
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: str | None = None


# Student Placement Record schemas
class StudentPlacementRecordBase(BaseModel):
    company_name: str
    job_role: str | None = None
    package: str | None = None
    selection_date: datetime | None = None
    status: str = "applied"  # applied, interviewed, selected, offered, joined, rejected


class StudentPlacementRecordCreate(StudentPlacementRecordBase):
    pass


class StudentPlacementRecordUpdate(BaseModel):
    company_name: str | None = None
    job_role: str | None = None
    package: str | None = None
    selection_date: datetime | None = None
    status: str | None = None


class StudentPlacementRecordOut(StudentPlacementRecordBase):
    id: int
    student_id: int
    offer_letter_uploaded: bool
    offer_letter_verified: bool
    is_self_reported: bool
    notes: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Offer Letter schemas
class OfferLetterBase(BaseModel):
    company_name: str
    file_name: str
    file_type: str


class OfferLetterOut(BaseModel):
    id: int
    student_id: int
    company_name: str
    file_name: str
    file_type: str
    verification_code: str
    is_verified: bool
    verified_by: str | None = None
    verified_at: datetime | None = None
    verification_notes: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VerificationResult(BaseModel):
    valid: bool
    company_name: str | None = None
    student_name: str | None = None
    student_roll_number: str | None = None
    message: str


class SubmissionCreate(BaseModel):
    """A placement a student asks the office to verify."""

    company_name: str = Field(..., min_length=1, max_length=255)
    job_role: str | None = None
    package: str | None = None
    selection_date: datetime | None = None
    status: str = "Selected"


class SubmissionOut(BaseModel):
    id: int
    company_name: str
    job_role: str | None = None
    package: str | None = None
    selection_date: datetime | None = None
    status: str
    approval_status: str
    approved_by: str | None = None
    approved_at: datetime | None = None
    offer_status: str = "offered"
    offer_deadline: datetime | None = None
    joining_date: datetime | None = None
    offer_status_note: str | None = None
    offer_status_updated_at: datetime | None = None
    offer_status_updated_by: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
