"""Drive schemas (Phase 12)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PlacementDriveBase(BaseModel):
    company_name: str
    company_email: str | None = None
    company_phone: str | None = None
    company_contact_person: str | None = None
    drive_date: datetime | None = None
    registration_start: datetime | None = None
    registration_end: datetime | None = None
    min_cgpa: str | None = None
    max_backlogs: str | None = None
    eligible_branches: str | None = None
    eligible_academic_years: str | None = None
    job_role: str | None = None
    package_min: str | None = None
    package_max: str | None = None
    job_location: str | None = None
    job_type: str = "full_time"
    has_online_test: bool = False
    has_group_discussion: bool = False
    has_technical_interview: bool = False
    has_hr_interview: bool = False
    has_final_round: bool = False
    status: str = "scheduled"


class PlacementDriveCreate(PlacementDriveBase):
    pass


class PlacementDriveUpdate(BaseModel):
    company_name: str | None = None
    company_email: str | None = None
    company_phone: str | None = None
    company_contact_person: str | None = None
    drive_date: datetime | None = None
    registration_start: datetime | None = None
    registration_end: datetime | None = None
    min_cgpa: str | None = None
    max_backlogs: str | None = None
    eligible_branches: str | None = None
    eligible_academic_years: str | None = None
    job_role: str | None = None
    package_min: str | None = None
    package_max: str | None = None
    job_location: str | None = None
    job_type: str | None = None
    has_online_test: bool | None = None
    has_group_discussion: bool | None = None
    has_technical_interview: bool | None = None
    has_hr_interview: bool | None = None
    has_final_round: bool | None = None
    status: str | None = None


class PlacementDriveOut(PlacementDriveBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DriveApplicationBase(BaseModel):
    drive_id: int
    student_id: int
    status: str = "applied"


class DriveApplicationCreate(DriveApplicationBase):
    pass


class DriveApplicationOut(DriveApplicationBase):
    id: int
    applied_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DriveApplicationUpdate(BaseModel):
    status: str


class DriveStageBase(BaseModel):
    drive_id: int
    stage_name: str
    stage_date: datetime | None = None
    status: str = "scheduled"


class DriveStageCreate(DriveStageBase):
    pass


class DriveStageOut(DriveStageBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
