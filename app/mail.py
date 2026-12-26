"""Sends email through an SMTP server. Every mail provider has one."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from app.config import settings
from app.errors import Unavailable

TIMEOUT = 10  # seconds
ENCRYPTED_FROM_THE_START = 465  # on every other port, starttls switches to it

logger = logging.getLogger(__name__)


def send(to: str, subject: str, text: str) -> None:
    """Send an email, and wait until the mail server has taken it.

    Some hosts pause an app as soon as it has answered, so an email that is sent in
    the background might never leave.
    """
    if not settings.smtp_host:  # only in local use, see can_send_mail in config.py
        print(
            "\nNo mail server is set up, so this email is only shown here.\n\n"
            f"To: {to}\nSubject: {subject}\n\n{text}",
            flush=True,
        )
        return

    message = EmailMessage()
    message["From"] = settings.mail_from or formataddr(("Lift Log", settings.smtp_user))
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid()
    message.set_content(text)
    try:
        deliver(message)
    except OSError as error:  # smtplib's own errors are OSErrors too
        logger.exception("An email could not be sent.")
        raise Unavailable("The email could not be sent. Try again later.") from error


def deliver(message: EmailMessage) -> None:
    host, port = settings.smtp_host, settings.smtp_port
    encryption = ssl.create_default_context()
    server: smtplib.SMTP
    if port == ENCRYPTED_FROM_THE_START:
        server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=encryption)
    else:
        server = smtplib.SMTP(host, port, timeout=TIMEOUT)
    with server:
        if port != ENCRYPTED_FROM_THE_START:
            server.starttls(context=encryption)
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)
