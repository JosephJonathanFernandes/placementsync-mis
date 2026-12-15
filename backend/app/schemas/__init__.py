"""Pydantic schemas package."""

from app.models.audit_log import AuditLog  # noqa: F401
from app.models.base import Base  # noqa: F401
from app.models.company import Company  # noqa: F401
from app.models.email import Email  # noqa: F401
from app.models.extraction_result import ExtractionResult  # noqa: F401
from app.models.gmail_credentials import GmailCredential  # noqa: F401
from app.models.placement_record import PlacementRecord  # noqa: F401
from app.models.student import Student  # noqa: F401
from app.models.user import User  # noqa: F401

from app.schemas.audit_log import AuditLogOut  # noqa: F401
from app.schemas.company import CompanyOut, CompanyWithPlacements  # noqa: F401
from app.schemas.email import EmailOut, EmailUploadResult  # noqa: F401
from app.schemas.extraction_result import (  # noqa: F401
    ApprovalAction,
    ExtractionResultCreate,
    ExtractionResultOut,
    ExtractionResultWithEmail,
    ExtractedStudent,
)
from app.schemas.placement_record import (  # noqa: F401
    PlacementRecordCreate,
    PlacementRecordOut,
    PlacementRecordUpdate,
    PlacementRecordWithDetails,
)
from app.schemas.student import (  # noqa: F401
    StudentOut,
    StudentCreate,
    StudentUpdate,
    StudentWithPlacements,
)
from app.schemas.drive import (  # noqa: F401
    DriveApplicationBase,
    DriveApplicationCreate,
    DriveApplicationOut,
    DriveApplicationUpdate,
    DriveStageBase,
    DriveStageCreate,
    DriveStageOut,
    PlacementDriveBase,
    PlacementDriveCreate,
    PlacementDriveOut,
    PlacementDriveUpdate,
)
from app.schemas.communication import (  # noqa: F401
    BulkSendRequest,
    BulkSendResult,
    CommunicationLogBase,
    CommunicationLogOut,
    EmailTemplateBase,
    EmailTemplateCreate,
    EmailTemplateOut,
    SMSTemplateBase,
    SMSTemplateCreate,
    SMSTemplateOut,
    WhatsAppTemplateBase,
    WhatsAppTemplateCreate,
    WhatsAppTemplateOut,
)
from app.schemas.student_user import (  # noqa: F401
    StudentPlacementRecordBase,
    StudentPlacementRecordCreate,
    StudentPlacementRecordOut,
    StudentPlacementRecordUpdate,
    StudentUserCreate,
    StudentUserLogin,
    StudentUserOut,
    StudentUserUpdate,
    SubmissionCreate,
    SubmissionOut,
    VerificationResult,
)
from app.schemas.tracking import (  # noqa: F401
    EntrepreneurshipTrackingBase,
    EntrepreneurshipTrackingCreate,
    EntrepreneurshipTrackingOut,
    GovernmentJobTrackingBase,
    GovernmentJobTrackingCreate,
    GovernmentJobTrackingOut,
    HigherStudiesTrackingBase,
    HigherStudiesTrackingCreate,
    HigherStudiesTrackingOut,
    StudentEligibilityBase,
    StudentEligibilityCreate,
    StudentEligibilityOut,
    StudentEligibilityUpdate,
)
from app.schemas.user import (  # noqa: F401
    LoginRequest,
    Token,
    TokenData,
    UserBase,
    UserCreate,
    UserOut,
    UserUpdate,
)

__all__ = [
    "AuditLogOut",
    "Base",
    "BulkSendRequest",
    "BulkSendResult",
    "CompanyOut",
    "CompanyWithPlacements",
    "CommunicationLogBase",
    "CommunicationLogOut",
    "DriveApplicationBase",
    "DriveApplicationCreate",
    "DriveApplicationOut",
    "DriveApplicationUpdate",
    "DriveStageBase",
    "DriveStageCreate",
    "DriveStageOut",
    "EmailOut",
    "EmailUploadResult",
    "EmailTemplateBase",
    "EmailTemplateCreate",
    "EmailTemplateOut",
    "EntrepreneurshipTrackingBase",
    "EntrepreneurshipTrackingCreate",
    "EntrepreneurshipTrackingOut",
    "ExtractionResultCreate",
    "ExtractionResultOut",
    "ExtractionResultWithEmail",
    "ExtractedStudent",
    "GovernmentJobTrackingBase",
    "GovernmentJobTrackingCreate",
    "GovernmentJobTrackingOut",
    "HigherStudiesTrackingBase",
    "HigherStudiesTrackingCreate",
    "HigherStudiesTrackingOut",
    "LoginRequest",
    "PlacementDriveBase",
    "PlacementDriveCreate",
    "PlacementDriveOut",
    "PlacementDriveUpdate",
    "PlacementRecordCreate",
    "PlacementRecordOut",
    "PlacementRecordUpdate",
    "PlacementRecordWithDetails",
    "SMSTemplateBase",
    "SMSTemplateCreate",
    "SMSTemplateOut",
    "StudentCreate",
    "StudentEligibilityBase",
    "StudentEligibilityCreate",
    "StudentEligibilityOut",
    "StudentEligibilityUpdate",
    "StudentOut",
    "StudentUpdate",
    "StudentPlacementRecordBase",
    "StudentPlacementRecordCreate",
    "StudentPlacementRecordOut",
    "StudentPlacementRecordUpdate",
    "StudentUserCreate",
    "StudentUserLogin",
    "StudentUserOut",
    "StudentUserUpdate",
    "SubmissionCreate",
    "SubmissionOut",
    "Token",
    "TokenData",
    "UserBase",
    "UserCreate",
    "UserOut",
    "UserUpdate",
    "VerificationResult",
    "WhatsAppTemplateBase",
    "WhatsAppTemplateCreate",
    "WhatsAppTemplateOut",
]
