"""Sending e-mail. SMTP when SMTP_HOST is set; otherwise the message is saved as a text file in the outbox folder.

The outbox mode exists so that password reset works on a laptop with no mail account: open the newest file in
backend/outbox/ and follow the link. It is for development only. (The message is not written to the server log,
because the log filter hides tokens, and reset links must never be in a log anyway.)
"""

from __future__ import annotations

import logging
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage

from app.core.config import Settings, get_settings

log = logging.getLogger("app.mail")


def send_email(to: str, subject: str, body: str, settings: Settings | None = None) -> None:
    """Never raises: a mail failure is logged, and must not change the response (that could reveal accounts)."""
    s = settings or get_settings()
    if not s.smtp_host:
        _save_to_outbox(s, to, subject, body)
        return
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = s.mail_from, to, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if s.smtp_username:
                smtp.login(s.smtp_username, s.smtp_password or "")
            smtp.send_message(message)
        log.info("mail sent to=%s subject=%r", to, subject)
    except (smtplib.SMTPException, OSError) as exc:
        log.error("mail to %s failed: %s", to, exc)


def _save_to_outbox(s: Settings, to: str, subject: str, body: str) -> None:
    try:
        folder = s.resolve(s.mail_outbox_dir)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = folder / f"{stamp}-{re.sub(r'[^A-Za-z0-9]+', '_', to)[:60]}.txt"
        path.write_text(f"To: {to}\nSubject: {subject}\n\n{body}", encoding="utf-8")
        log.warning("mail NOT sent (no SMTP_HOST); saved for development at %s", path)
    except OSError as exc:
        log.error("could not save mail to the outbox: %s", exc)
