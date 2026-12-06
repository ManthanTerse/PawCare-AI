"""Send contact-form messages to the team e-mail through SMTP (settings from .env)."""

import smtplib
from email.message import EmailMessage

from flask import current_app


class EmailNotConfiguredError(Exception):
    """Raised when SMTP settings are missing in .env."""


def send_contact_email(sender_name, sender_email, message_text):
    """Build and send one e-mail. Raises on failure so the route can show an error."""
    config = current_app.config
    required = ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "CONTACT_RECEIVER_EMAIL"]
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise EmailNotConfiguredError(f"E-mail is not configured yet (missing: {', '.join(missing)}).")

    email = EmailMessage()
    email["Subject"] = f"PawCare AI contact form - {sender_name}"
    email["From"] = config["SMTP_USERNAME"]
    email["To"] = config["CONTACT_RECEIVER_EMAIL"]
    email["Reply-To"] = sender_email
    email.set_content(f"Name: {sender_name}\nEmail: {sender_email}\n\nMessage:\n{message_text}")

    with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PORT"], timeout=20) as server:
        server.starttls()
        server.login(config["SMTP_USERNAME"], config["SMTP_PASSWORD"])
        server.send_message(email)
