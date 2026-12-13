"""Communication hub routes (Phase 13).

Endpoints:
    POST   /api/communication/templates/email          - Create email template
    GET    /api/communication/templates/email          - List email templates
    POST   /api/communication/templates/sms            - Create SMS template
    GET    /api/communication/templates/sms            - List SMS templates
    POST   /api/communication/templates/whatsapp       - Create WhatsApp template
    GET    /api/communication/templates/whatsapp       - List WhatsApp templates
    POST   /api/communication/bulk-send                - Bulk send communications
    GET    /api/communication/logs                     - List communication logs
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.communication import (
    CommunicationLog,
    EmailTemplate,
    SMSTemplate,
    WhatsAppTemplate,
)
from app.models.student_user import StudentUser
from app.schemas.communication import (
    BulkSendRequest,
    BulkSendResult,
    CommunicationLogOut,
    EmailTemplateCreate,
    EmailTemplateOut,
    SMSTemplateCreate,
    SMSTemplateOut,
    WhatsAppTemplateCreate,
    WhatsAppTemplateOut,
)

router = APIRouter(prefix="/api/communication", tags=["communication"])


# ---------------------------------------------------------------------------
# Email templates
# ---------------------------------------------------------------------------


@router.post(
    "/templates/email",
    response_model=EmailTemplateOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an email template (placement officer only)",
)
def create_email_template(
    current_user: PlacementOfficerUser,
    template_in: EmailTemplateCreate,
    db: Session = Depends(get_db),
) -> EmailTemplateOut:
    """Create an email template."""
    template = EmailTemplate(**template_in.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    logger.info(
        "Email template created by %s: %s",
        current_user.username,
        template.name,
    )
    return template


@router.get(
    "/templates/email",
    response_model=list[EmailTemplateOut],
    summary="List email templates",
)
def list_email_templates(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[EmailTemplateOut]:
    """List all email templates."""
    templates = (
        db.query(EmailTemplate)
        .filter(EmailTemplate.is_active == True)  # noqa: E712
        .order_by(EmailTemplate.created_at.desc())
        .all()
    )
    return templates


# ---------------------------------------------------------------------------
# SMS templates
# ---------------------------------------------------------------------------


@router.post(
    "/templates/sms",
    response_model=SMSTemplateOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an SMS template (placement officer only)",
)
def create_sms_template(
    current_user: PlacementOfficerUser,
    template_in: SMSTemplateCreate,
    db: Session = Depends(get_db),
) -> SMSTemplateOut:
    """Create an SMS template."""
    template = SMSTemplate(**template_in.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    logger.info("SMS template created by %s: %s", current_user.username, template.name)
    return template


@router.get(
    "/templates/sms",
    response_model=list[SMSTemplateOut],
    summary="List SMS templates",
)
def list_sms_templates(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[SMSTemplateOut]:
    """List all SMS templates."""
    templates = (
        db.query(SMSTemplate)
        .filter(SMSTemplate.is_active == True)  # noqa: E712
        .order_by(SMSTemplate.created_at.desc())
        .all()
    )
    return templates


# ---------------------------------------------------------------------------
# WhatsApp templates
# ---------------------------------------------------------------------------


@router.post(
    "/templates/whatsapp",
    response_model=WhatsAppTemplateOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a WhatsApp template (placement officer only)",
)
def create_whatsapp_template(
    current_user: PlacementOfficerUser,
    template_in: WhatsAppTemplateCreate,
    db: Session = Depends(get_db),
) -> WhatsAppTemplateOut:
    """Create a WhatsApp template."""
    template = WhatsAppTemplate(**template_in.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    logger.info(
        "WhatsApp template created by %s: %s",
        current_user.username,
        template.name,
    )
    return template


@router.get(
    "/templates/whatsapp",
    response_model=list[WhatsAppTemplateOut],
    summary="List WhatsApp templates",
)
def list_whatsapp_templates(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[WhatsAppTemplateOut]:
    """List all WhatsApp templates."""
    templates = (
        db.query(WhatsAppTemplate)
        .filter(WhatsAppTemplate.is_active == True)  # noqa: E712
        .order_by(WhatsAppTemplate.created_at.desc())
        .all()
    )
    return templates


# ---------------------------------------------------------------------------
# Bulk send
# ---------------------------------------------------------------------------


@router.post(
    "/bulk-send",
    response_model=BulkSendResult,
    summary="Bulk send communications (placement officer only)",
)
def bulk_send(
    current_user: PlacementOfficerUser,
    request: BulkSendRequest,
    db: Session = Depends(get_db),
) -> BulkSendResult:
    """Send bulk communications to students."""
    from app.models.student_user import StudentUser

    # Determine recipients
    query = db.query(StudentUser).filter(StudentUser.is_active == True)  # noqa: E712

    if request.student_ids:
        query = query.filter(StudentUser.id.in_(request.student_ids))
    if request.branch:
        query = query.filter(StudentUser.branch == request.branch)
    if request.company_name:
        # Filter by students who have placement records with this company
        from app.models.student_user import StudentPlacementRecord

        student_ids = (
            db.query(StudentPlacementRecord.student_id)
            .filter(StudentPlacementRecord.company_name == request.company_name)
            .distinct()
        )
        query = query.filter(StudentUser.id.in_(student_ids))

    students = query.all()

    sent_count = 0
    failed_count = 0
    errors: list[str] = []

    for student in students:
        recipient = None
        if request.channel == "email":
            recipient = student.email
        elif request.channel == "sms":
            recipient = student.phone
        elif request.channel == "whatsapp":
            recipient = student.phone

        if not recipient:
            failed_count += 1
            errors.append(f"No {request.channel} for student {student.email}")
            continue

        # Build message
        if request.template_id:
            if request.channel == "email":
                template = (
                    db.query(EmailTemplate)
                    .filter(EmailTemplate.id == request.template_id)
                    .first()
                )
            elif request.channel == "sms":
                template = (
                    db.query(SMSTemplate)
                    .filter(SMSTemplate.id == request.template_id)
                    .first()
                )
            elif request.channel == "whatsapp":
                template = (
                    db.query(WhatsAppTemplate)
                    .filter(WhatsAppTemplate.id == request.template_id)
                    .first()
                )
            else:
                template = None

            if template:
                message = template.message
                subject = getattr(template, "subject", None)
            else:
                message = request.custom_message or ""
                subject = request.subject
        else:
            message = request.custom_message or ""
            subject = request.subject

        if not message:
            failed_count += 1
            errors.append(f"No message content for student {student.email}")
            continue

        # Simulate sending (in real implementation, integrate with email/SMS/WhatsApp APIs)
        try:
            log = CommunicationLog(
                student_id=student.id,
                channel=request.channel,
                recipient=recipient,
                subject=subject,
                message=message,
                status="sent",
            )
            db.add(log)
            sent_count += 1
        except Exception as exc:
            logger.exception("Failed to send to %s", recipient)
            failed_count += 1
            errors.append(f"Failed to send to {recipient}: {exc}")

    db.commit()

    logger.info(
        "Bulk send by %s: %s sent, %s failed",
        current_user.username,
        sent_count,
        failed_count,
    )

    return BulkSendResult(
        sent_count=sent_count,
        failed_count=failed_count,
        total=sent_count + failed_count,
        errors=errors,
    )


# ---------------------------------------------------------------------------
# Communication logs
# ---------------------------------------------------------------------------


@router.get(
    "/logs",
    response_model=list[CommunicationLogOut],
    summary="List communication logs (placement officer only)",
)
def list_communication_logs(
    current_user: PlacementOfficerUser,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[CommunicationLogOut]:
    """List all communication logs."""
    logs = (
        db.query(CommunicationLog)
        .order_by(CommunicationLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return logs
