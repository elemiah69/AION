"""Envoi d'e-mails transactionnels.

- `memory` : les messages restent en mémoire (tests).
- `console` : le message est écrit dans les logs (développement local uniquement).
- `smtp` : envoi réel par SMTP (Mailpit en local, fournisseur transactionnel en production).
"""

import asyncio
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import log


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    body: str


outbox: list[OutgoingEmail] = []


def _send_smtp(msg: OutgoingEmail) -> None:
    s = get_settings()
    email = EmailMessage()
    email["From"], email["To"], email["Subject"] = s.mail_from, msg.to, msg.subject
    email.set_content(msg.body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
        if s.smtp_starttls:
            smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(email)


async def send_email(to: str, subject: str, body: str) -> None:
    msg = OutgoingEmail(to=to, subject=subject, body=body)
    backend = get_settings().mail_backend
    if backend == "memory":
        outbox.append(msg)
    elif backend == "console":
        if get_settings().is_production:
            raise RuntimeError("Le mode console est interdit en production")
        log.info("email_console", to=to, subject=subject, preview=body)
    elif backend == "smtp":
        await asyncio.to_thread(_send_smtp, msg)
    else:
        raise RuntimeError(f"AION_MAIL_BACKEND inconnu : {backend}")
