"""Adaptador de correo. En desarrollo apunta a Mailpit; nunca envía desde pruebas."""

import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage as MimeMessage

from app.core.config import get_settings

logger = logging.getLogger("vence360.email")


@dataclass
class OutgoingEmail:
    to: list[str]
    subject: str
    text: str
    html: str | None = None
    tags: dict[str, str] = field(default_factory=dict)


# Bandeja en memoria para pruebas (EMAIL_BACKEND=memory)
outbox: list[OutgoingEmail] = []


def send_email(msg: OutgoingEmail) -> bool:
    s = get_settings()
    if s.email_backend == "memory":
        outbox.append(msg)
        return True
    if s.email_backend == "console":
        logger.info("Correo (consola)", extra={"extra_fields": {"to_count": len(msg.to), "subject": msg.subject}})
        return True
    mime = MimeMessage()
    mime["From"] = s.email_from
    mime["To"] = ", ".join(msg.to)
    mime["Subject"] = msg.subject
    mime.set_content(msg.text)
    if msg.html:
        mime.add_alternative(msg.html, subtype="html")
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_use_tls:
                smtp.starttls(context=ssl.create_default_context())
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(mime)
        return True
    except Exception:
        logger.exception("Fallo al enviar correo", extra={"extra_fields": {"subject": msg.subject}})
        return False
