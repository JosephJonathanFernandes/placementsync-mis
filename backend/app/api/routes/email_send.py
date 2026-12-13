"""Email sending API routes (Phase 17).

Endpoints:
    POST   /api/email/send           - Send a single email
    POST   /api/bulk-send-email      - Bulk send emails to students
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PlacementOfficerUser
from app.core.database import get_db
from app.core.logging import logger
from app.models.student_user import StudentUser
from app.services.notification_service.email_sender import email_sender
from app.services.notification_service.service import manager

router = APIRouter(prefix="/api/email", tags=["email-send"])


@router.post(
    "/send",
    summary="Send a single email",
)
def send_email(
    current_user: PlacementOfficerUser,
    to_email: str,
    subject: str,
    body: str,
    is_html: bool = False,
    db: Session = Depends(get_db),
) -> dict:
    """Send a single email via SMTP."""
    success = email_sender.send_email(
        to_email=to_email,
        subject=subject,
        body=body,
        is_html=is_html,
    )

    if success:
        logger.info("Email sent by %s to %s: %s", current_user.username, to_email, subject)
        return {"message": "Email sent successfully"}

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to send email",
    )


@router.post(
    "/bulk-send",
    summary="Bulk send emails to students",
)
def bulk_send_emails(
    current_user: PlacementOfficerUser,
    student_ids: list[int],
    subject: str,
    body: str,
    is_html: bool = False,
    db: Session = Depends(get_db),
) -> dict:
    """Send bulk emails to selected students."""
    students = (
        db.query(StudentUser)
        .filter(StudentUser.id.in_(student_ids), StudentUser.is_active == True)  # noqa: E712
        .all()
    )

    if not students:
        raise HTTPException(status_code=404, detail="No students found")

    recipients = []
    for student in students:
        if student.email:
            recipients.append(
                {
                    "email": student.email,
                    "subject": subject,
                    "message": body,
                    "is_html": is_html,
                }
            )

    result = email_sender.send_bulk_emails(recipients)

    logger.info(
        "Bulk email sent by %s: %s sent, %s failed",
        current_user.username,
        result["sent"],
        result["failed"],
    )

    return {
        "message": f"Bulk email sent: {result['sent']} sent, {result['failed']} failed",
        "sent": result["sent"],
        "failed": result["failed"],
        "total": result["total"],
        "errors": result["errors"],
    }
