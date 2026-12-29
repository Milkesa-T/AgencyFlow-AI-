import asyncio
import logging
import smtplib
import uuid
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailSendResult:
    """Outcome of a single email dispatch attempt."""

    success: bool
    provider_message_id: str | None = None
    error_message: str | None = None


class EmailProvider(Protocol):
    """Abstract email provider interface so SMTP/API providers can be swapped cleanly."""

    async def send_email(
        self,
        *,
        to_email: str,
        from_email: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> EmailSendResult: ...


class SMTPEmailProvider:
    """SMTP email provider compatible with Mailpit (dev) and standard SMTP relays (prod)."""

    def _send_sync(
        self,
        *,
        to_email: str,
        from_email: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> EmailSendResult:
        settings = get_settings()
        message_id = f"<{uuid.uuid4()}@agencyflow.local>"

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = to_email
        msg["Message-ID"] = message_id
        msg.set_content(body_text)
        if body_html:
            msg.add_alternative(body_html, subtype="html")

        try:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            ) as server:
                if settings.smtp_use_tls:
                    server.starttls()
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
            return EmailSendResult(success=True, provider_message_id=message_id)
        except (smtplib.SMTPException, OSError) as exc:
            logger.warning("SMTP send failed to %s: %s", to_email, type(exc).__name__)
            return EmailSendResult(
                success=False,
                error_message=f"SMTP delivery failed ({type(exc).__name__}): {exc}",
            )

    async def send_email(
        self,
        *,
        to_email: str,
        from_email: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> EmailSendResult:
        return await asyncio.to_thread(
            self._send_sync,
            to_email=to_email,
            from_email=from_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
        )


def get_email_provider() -> EmailProvider:
    return SMTPEmailProvider()
