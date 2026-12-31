"""Account emails. Sent from a background thread so requests do not wait on SMTP."""

import asyncio

from app.config.settings import ENVIRONMENT, FRONTEND_URL

from app.services.email_service import EmailService


def _frontend(path: str) -> str:
    return FRONTEND_URL + path


def deliver(to_email: str, subject: str, body: str, link: str) -> None:
    sent = asyncio.run(EmailService().send_email(to_email, subject, body))
    # Without working email, developers still need the link.
    if not sent and ENVIRONMENT == "development":
        print(f"✉️  Email not sent. Development link for {to_email}: {link}")


def send_verification(to_email: str, token: str) -> None:
    link = _frontend(f"/verify-email?token={token}")
    deliver(
        to_email,
        "Verify your email",
        f'<p>Confirm your professor account:</p><p><a href="{link}">{link}</a></p>'
        "<p>The link works for 24 hours. If you did not sign up, ignore this email.</p>",
        link,
    )


def send_approved(to_email: str) -> None:
    link = _frontend("/admin/login")
    deliver(
        to_email,
        "Your professor account is approved",
        f'<p>You can now sign in: <a href="{link}">{link}</a></p>',
        link,
    )
