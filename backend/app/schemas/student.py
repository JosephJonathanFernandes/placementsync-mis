"""Student schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class StudentBase(BaseModel):
    name: str
    registration_number: Optional[str] = None
    branch: Optional[str] = None


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    name: Optional[str] = None
    registration_number: Optional[str] = None
    branch: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    cgpa: Optional[float] = Field(default=None, ge=0, le=10)
    backlogs: Optional[int] = Field(default=None, ge=0)
    academic_year: Optional[str] = None
    is_active: Optional[bool] = None


class StudentOut(StudentBase):
    id: int
    email: Optional[str] = None
    phone: Optional[str] = None
    cgpa: Optional[float] = None
    backlogs: Optional[int] = None
    academic_year: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentWithPlacements(StudentOut):
    placement_count: int = 0


class StudentRosterOut(StudentOut):
    """A roster row: master data plus how many approved offers it has."""

    placement_count: int = 0


class StudentRosterPage(BaseModel):
    total: int
    items: list[StudentRosterOut]


class PlacementHistoryItem(BaseModel):
    id: int
    company_name: Optional[str] = None
    job_role: Optional[str] = None
    package: Optional[str] = None
    selection_date: Optional[datetime] = None
    status: str
    approval_status: str
    approved_by: Optional[str] = None
    offer_status: str = "offered"
    offer_deadline: Optional[datetime] = None
    joining_date: Optional[datetime] = None
    offer_status_note: Optional[str] = None
    created_at: datetime


class StudentDetailOut(StudentRosterOut):
    placements: list[PlacementHistoryItem] = []
    has_portal_account: bool = False
    portal_verified: Optional[bool] = None


class StudentRosterUpdate(BaseModel):
    """Officer edits to master data. Omitted fields are left untouched."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    branch: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    cgpa: Optional[float] = Field(default=None, ge=0, le=10)
    backlogs: Optional[int] = Field(default=None, ge=0)
    academic_year: Optional[str] = None
    is_active: Optional[bool] = None
