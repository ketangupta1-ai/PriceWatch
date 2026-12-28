"""Outgoing email. Without SMTP settings, messages are written to the log."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import Settings

log = logging.getLogger("app.mail")


def send(settings: Settings, to: str, subject: str, body: str) -> str:
    """Return 'sent', 'logged' (email not set up) or 'failed'."""
    subject = " ".join(subject.split())  # headers must be a single line
    if not settings.email_configured:
        log.warning("Email is not set up. To %s: %s\n%s", to, subject, body)
        return "logged"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.alert_from or settings.smtp_user
    message["To"] = to
    message.set_content(body)
    context = ssl.create_default_context()
    try:
        if settings.smtp_port == 465:
            server = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=30, context=context)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30)
        with server:
            if settings.smtp_port != 465:
                server.starttls(context=context)
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        log.error("Could not send email: %s", error)
        return "failed"
    return "sent"
