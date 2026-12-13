"""Email sending service using SMTP (Phase 17)."""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from app.core.config import settings
from app.core.logging import logger


class EmailSender:
    """Send emails via SMTP."""

    def __init__(
        self,
        smtp_host: str | None = None,
        smtp_port: int | None = None,
        smtp_user: str | None = None,
        smtp_password: str | None = None,
        use_tls: bool = True,
    ):
        self.smtp_host = smtp_host or settings.smtp_host
        self.smtp_port = smtp_port or settings.smtp_port
        self.smtp_user = smtp_user or settings.smtp_user
        self.smtp_password = smtp_password or settings.smtp_password
        self.use_tls = use_tls

    def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        is_html: bool = False,
    ) -> bool:
        """Send an email via SMTP."""
        try:
            msg = MIMEMultipart()
            msg["From"] = self.smtp_user
            msg["To"] = to_email
            msg["Subject"] = subject

            msg.attach(MIMEText(body, "html" if is_html else "plain"))

            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                if self.use_tls:
                    server.starttls()
                if self.smtp_user and self.smtp_password:
                    server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)

            logger.info("Email sent to %s: %s", to_email, subject)
            return True
        except Exception as exc:
            logger.exception("Failed to send email to %s", to_email)
            return False

    def send_bulk_emails(
        self,
        recipients: list[dict[str, str]],
    ) -> dict:
        """Send bulk emails."""
        sent = 0
        failed = 0
        errors: list[str] = []

        for recipient in recipients:
            try:
                success = self.send_email(
                    to_email=recipient.get("email", ""),
                    subject=recipient.get("subject", ""),
                    body=recipient.get("message", ""),
                    is_html=recipient.get("is_html", False),
                )
                if success:
                    sent += 1
                else:
                    failed += 1
                    errors.append(f"Failed to send to {recipient.get('email', 'unknown')}")
            except Exception as exc:
                failed += 1
                errors.append(f"Failed to send to {recipient.get('email', 'unknown')}: {exc}")

        return {
            "sent": sent,
            "failed": failed,
            "total": sent + failed,
            "errors": errors,
        }


# Global email sender instance
email_sender = EmailSender()
