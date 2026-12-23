"""Placement record schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PlacementRecordBase(BaseModel):
    student_id: int
    company_id: int
    job_role: Optional[str] = None
    package: Optional[str] = None
    selection_date: Optional[datetime] = None
    status: str = "Selected"


class PlacementRecordCreate(PlacementRecordBase):
    email_id: Optional[int] = None
    extraction_result_id: Optional[int] = None


class PlacementRecordCorrection(BaseModel):
    """Officer corrections to an approved register row (Phase 27).

    Only the placement facts an officer can verify from the source email are
    editable. The student/company link and ``approval_status`` are deliberately
    absent so a correction can never bypass the human verification gate.
    Omitted fields are left untouched; explicit ``null`` clears an optional one.
    """

    job_role: Optional[str] = Field(default=None, max_length=255)
    package: Optional[str] = Field(default=None, max_length=100)
    selection_date: Optional[datetime] = None
    status: Optional[str] = Field(default=None, max_length=50)


class PlacementRecordUpdate(BaseModel):
    job_role: Optional[str] = None
    package: Optional[str] = None
    selection_date: Optional[datetime] = None
    status: Optional[str] = None
    approval_status: Optional[str] = None


class PlacementRecordOut(PlacementRecordBase):
    id: int
    approval_status: str
    email_id: Optional[int] = None
    extraction_result_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    offer_status: str = "offered"
    offer_deadline: Optional[datetime] = None
    joining_date: Optional[datetime] = None
    offer_status_note: Optional[str] = None
    offer_status_updated_at: Optional[datetime] = None
    offer_status_updated_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlacementRecordWithDetails(PlacementRecordOut):
    student_name: Optional[str] = None
    student_registration_number: Optional[str] = None
    student_branch: Optional[str] = None
    company_name: Optional[str] = None
