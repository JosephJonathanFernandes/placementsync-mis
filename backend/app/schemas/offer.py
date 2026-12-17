"""Offer lifecycle and placement policy schemas (Phase 24)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlacementPolicyOut(BaseModel):
    one_offer_policy: bool
    dream_offer_threshold: Optional[float] = None
    dream_offer_delta: Optional[float] = None
    policy_note: Optional[str] = None
    updated_by: Optional[str] = None
    updated_at: Optional[datetime] = None


class PlacementPolicyUpdate(BaseModel):
    """Officer edits to the singleton policy. Omitted fields are untouched."""

    one_offer_policy: Optional[bool] = None
    dream_offer_threshold: Optional[float] = Field(default=None, ge=0)
    dream_offer_delta: Optional[float] = Field(default=None, ge=0)
    policy_note: Optional[str] = None

    @field_validator("dream_offer_threshold", "dream_offer_delta")
    @classmethod
    def _finite(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and value != value:  # NaN
            raise ValueError("must be a number")
        return value


class OfferStatusUpdate(BaseModel):
    """Officer status change (or student accept/decline, minus the extras)."""

    offer_status: str = Field(..., min_length=1, max_length=20)
    note: Optional[str] = Field(default=None, max_length=2000)
    offer_deadline: Optional[datetime] = None
    joining_date: Optional[datetime] = None


class OfferStatusResponse(BaseModel):
    id: int
    company_name: Optional[str] = None
    job_role: Optional[str] = None
    package: Optional[str] = None
    approval_status: str
    offer_status: str
    offer_deadline: Optional[datetime] = None
    joining_date: Optional[datetime] = None
    offer_status_note: Optional[str] = None
    offer_status_updated_at: Optional[datetime] = None
    offer_status_updated_by: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
