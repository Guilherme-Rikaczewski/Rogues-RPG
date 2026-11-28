# type: ignore
import os
import smtplib
import ssl
from urllib.parse import urlencode

from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()


SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM")
CHANGE_PASSWORD_LINK = os.getenv("CHANGE_PASSWORD_LINK")


def send_email(
    to_email: str,
    subject: str,
    body: str
) -> bool:
    message = EmailMessage()

    message["From"] = SMTP_FROM
    message["To"] = to_email
    message["Subject"] = subject

    message.set_content(body)

    missing_settings = [
        name
        for name, value in (
            ("SMTP_HOST", SMTP_HOST),
            ("SMTP_USER", SMTP_USER),
            ("SMTP_PASSWORD", SMTP_PASSWORD),
            ("SMTP_FROM", SMTP_FROM),
        )
        if not value
    ]
    if missing_settings:
        raise RuntimeError(
            "Missing SMTP configuration: " + ", ".join(missing_settings)
        )

    if SMTP_PORT == 465:
        smtp = smtplib.SMTP_SSL(
            SMTP_HOST,
            SMTP_PORT,
            timeout=20,
            context=ssl.create_default_context(),
        )
    elif SMTP_PORT == 587:
        smtp = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
    else:
        raise ValueError("SMTP_PORT must be 465 (SSL) or 587 (STARTTLS)")

    try:
        if SMTP_PORT == 587:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(message)
        return True
    finally:
        smtp.close()


def send_password_reset_email(to_email: str, token: str) -> bool:
    if not CHANGE_PASSWORD_LINK:
        raise RuntimeError("CHANGE_PASSWORD_LINK is not configured")

    separator = "&" if "?" in CHANGE_PASSWORD_LINK else "?"
    link = f"{CHANGE_PASSWORD_LINK}{separator}{urlencode({'token': token})}"
    body = (
        "Hello,\n\nUse the following link to choose a new Dice Tales password. "
        "This link expires in one hour and can only be used once:\n\n"
        f"{link}\n\nIf you did not request this change, you can ignore this email."
    )
    return send_email(to_email, "Dice Tales: Password change", body)
