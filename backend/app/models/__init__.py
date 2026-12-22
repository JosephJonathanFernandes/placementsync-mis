"""Database models package."""

from app.models.audit_log import AuditLog  # noqa: F401
from app.models.base import Base  # noqa: F401
from app.models.company import Company  # noqa: F401
from app.models.email import Email  # noqa: F401
from app.models.extraction_result import ExtractionResult  # noqa: F401
from app.models.gmail_credentials import GmailCredential  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.placement_policy import PlacementPolicy  # noqa: F401
from app.models.placement_record import PlacementRecord  # noqa: F401
from app.models.student import Student  # noqa: F401
from app.models.communication import CommunicationLog, EmailTemplate, SMSTemplate, WhatsAppTemplate  # noqa: F401
from app.models.drive import DriveApplication, DriveStage, PlacementDrive  # noqa: F401
from app.models.student_user import OfferLetter, StudentPlacementRecord, StudentUser  # noqa: F401
from app.models.tracking import (
    AlumniTracking,
    EntrepreneurshipTracking,
    GovernmentJobTracking,
    HigherStudiesTracking,
    StudentEligibility,
)  # noqa: F401
from app.models.user import User  # noqa: F401

__all__ = [
    "Base",
    "Student",
    "Company",
    "PlacementRecord",
    "PlacementPolicy",
    "Email",
    "ExtractionResult",
    "GmailCredential",
    "Notification",
    "AuditLog",
    "User",
    "StudentUser",
    "StudentPlacementRecord",
    "OfferLetter",
    "PlacementDrive",
    "DriveApplication",
    "DriveStage",
    "EmailTemplate",
    "SMSTemplate",
    "WhatsAppTemplate",
    "CommunicationLog",
    "StudentEligibility",
    "AlumniTracking",
    "HigherStudiesTracking",
    "EntrepreneurshipTracking",
    "GovernmentJobTracking",
]
