"""Email alerts over SMTP."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import Settings
from .money import format_price

log = logging.getLogger(__name__)


def send_email(settings: Settings, subject: str, body: str) -> None:
    message = EmailMessage()
    message["Subject"] = " ".join(subject.split())  # headers must be a single line
    message["From"] = settings.alert_from or settings.smtp_user
    message["To"] = settings.alert_to
    message.set_content(body)

    context = ssl.create_default_context()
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


def send_drop_alert(
    settings: Settings,
    name: str,
    url: str,
    currency: str,
    old_cents: int | None,
    new_cents: int,
    target_cents: int | None,
) -> str:
    """Send one alert. Returns 'sent', 'logged' (email not set up) or 'failed'."""
    price = format_price(new_cents, currency)
    lines = [name, "", f"Current price: {price}"]
    if old_cents is not None and old_cents > new_cents:
        saved = format_price(old_cents - new_cents, currency)
        percent = (old_cents - new_cents) * 100 / old_cents
        lines.append(f"Previous price: {format_price(old_cents, currency)}")
        lines.append(f"You save: {saved} ({percent:.1f}%)")
    if target_cents is not None:
        lines.append(f"Your target: {format_price(target_cents, currency)}")
    lines += ["", url]
    subject, body = f"Price drop: {name} is now {price}", "\n".join(lines)

    if not settings.email_configured:
        log.warning("Email is not set up, so this alert was not sent:\n%s\n%s", subject, body)
        return "logged"
    try:
        send_email(settings, subject, body)
    except (OSError, smtplib.SMTPException) as error:
        log.error("Could not send the alert email: %s", error)
        return "failed"
    log.info("Alert email sent: %s", subject)
    return "sent"
