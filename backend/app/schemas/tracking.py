"""Tracking schemas (Phase 14-15)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class StudentEligibilityBase(BaseModel):
    semester: int
    cgpa: str | None = None
    total_backlogs: str | None = None
    total_arrears: str | None = None
    is_eligible: bool = True
    eligibility_notes: str | None = None


class StudentEligibilityCreate(StudentEligibilityBase):
    pass


class StudentEligibilityUpdate(BaseModel):
    cgpa: str | None = None
    total_backlogs: str | None = None
    total_arrears: str | None = None
    is_eligible: bool | None = None
    eligibility_notes: str | None = None


class StudentEligibilityOut(StudentEligibilityBase):
    id: int
    student_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AlumniTrackingBase(BaseModel):
    current_company: str | None = None
    current_role: str | None = None
    current_package: str | None = None
    current_location: str | None = None
    joined_date: datetime | None = None
    is_still_employed: bool = True
    promotion_history: str | None = None
    notes: str | None = None


class AlumniTrackingCreate(AlumniTrackingBase):
    pass


class AlumniTrackingOut(AlumniTrackingBase):
    id: int
    student_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HigherStudiesTrackingBase(BaseModel):
    exam_name: str
    exam_date: datetime | None = None
    score: str | None = None
    percentile: str | None = None
    rank: str | None = None
    university: str | None = None
    course: str | None = None
    country: str | None = None
    is_admitted: bool = False
    admission_date: datetime | None = None
    notes: str | None = None


class HigherStudiesTrackingCreate(HigherStudiesTrackingBase):
    pass


class HigherStudiesTrackingOut(HigherStudiesTrackingBase):
    id: int
    student_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EntrepreneurshipTrackingBase(BaseModel):
    startup_name: str
    industry: str | None = None
    description: str | None = None
    founded_date: datetime | None = None
    website: str | None = None
    is_active: bool = True
    funding_amount: str | None = None
    team_size: str | None = None


class EntrepreneurshipTrackingCreate(EntrepreneurshipTrackingBase):
    pass


class EntrepreneurshipTrackingOut(EntrepreneurshipTrackingBase):
    id: int
    student_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GovernmentJobTrackingBase(BaseModel):
    exam_name: str
    exam_date: datetime | None = None
    score: str | None = None
    rank: str | None = None
    post: str | None = None
    department: str | None = None
    location: str | None = None
    is_selected: bool = False
    joining_date: datetime | None = None
    notes: str | None = None


class GovernmentJobTrackingCreate(GovernmentJobTrackingBase):
    pass


class GovernmentJobTrackingOut(GovernmentJobTrackingBase):
    id: int
    student_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
