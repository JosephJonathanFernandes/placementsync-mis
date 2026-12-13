"""Communication schemas (Phase 13)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class EmailTemplateBase(BaseModel):
    name: str
    subject: str
    body: str
    category: str | None = None
    is_active: bool = True


class EmailTemplateCreate(EmailTemplateBase):
    pass


class EmailTemplateOut(EmailTemplateBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SMSTemplateBase(BaseModel):
    name: str
    message: str
    category: str | None = None
    is_active: bool = True


class SMSTemplateCreate(SMSTemplateBase):
    pass


class SMSTemplateOut(SMSTemplateBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WhatsAppTemplateBase(BaseModel):
    name: str
    message: str
    category: str | None = None
    is_active: bool = True


class WhatsAppTemplateCreate(WhatsAppTemplateBase):
    pass


class WhatsAppTemplateOut(WhatsAppTemplateBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CommunicationLogBase(BaseModel):
    student_id: int | None = None
    channel: str
    recipient: str
    subject: str | None = None
    message: str
    status: str = "sent"


class CommunicationLogOut(CommunicationLogBase):
    id: int
    sent_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class BulkSendRequest(BaseModel):
    channel: str  # email, sms, whatsapp
    template_id: int | None = None
    custom_message: str | None = None
    subject: str | None = None
    student_ids: list[int] | None = None
    branch: str | None = None
    company_name: str | None = None


class BulkSendResult(BaseModel):
    sent_count: int
    failed_count: int
    total: int
    errors: list[str] = []
