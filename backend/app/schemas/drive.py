"""Drive schemas (Phase 12)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

DRIVE_STATUSES = ("scheduled", "ongoing", "completed", "cancelled")
DRIVE_JOB_TYPES = ("full_time", "internship", "both")


def _clean_status(value: str) -> str:
    normalised = (value or "").strip().lower()
    if normalised not in DRIVE_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(DRIVE_STATUSES)}")
    return normalised


def _clean_job_type(value: str) -> str:
    normalised = (value or "").strip().lower()
    if normalised not in DRIVE_JOB_TYPES:
        raise ValueError(f"job_type must be one of: {', '.join(DRIVE_JOB_TYPES)}")
    return normalised


def _clean_company_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("company_name cannot be blank")
    return cleaned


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

    @field_validator("company_name")
    @classmethod
    def _company_name(cls, value: str) -> str:
        return _clean_company_name(value)

    @field_validator("status")
    @classmethod
    def _status(cls, value: str) -> str:
        return _clean_status(value)

    @field_validator("job_type")
    @classmethod
    def _job_type(cls, value: str) -> str:
        return _clean_job_type(value)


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

    @field_validator("company_name")
    @classmethod
    def _company_name(cls, value: str | None) -> str | None:
        return _clean_company_name(value) if value is not None else None

    @field_validator("status")
    @classmethod
    def _status(cls, value: str | None) -> str | None:
        return _clean_status(value) if value is not None else None

    @field_validator("job_type")
    @classmethod
    def _job_type(cls, value: str | None) -> str | None:
        return _clean_job_type(value) if value is not None else None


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
