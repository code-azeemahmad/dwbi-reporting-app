"""One-time email codes shared by teacher sign-up and password reset (ADR-012).

Codes are 6 random digits, stored only as a keyed hash, valid for OTP_TTL_MINUTES, and
die after OTP_MAX_ATTEMPTS wrong guesses. A new code replaces the previous one and can
be requested once per OTP_RESEND_COOLDOWN_SECONDS.
"""

import logging
from datetime import UTC, datetime, timedelta
from math import ceil

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainValidationError, ServiceUnavailableError
from app.core.security import hash_otp, new_otp, otp_matches
from app.models.verification import OneTimeCode
from app.services import email_service

logger = logging.getLogger(__name__)

SIGNUP = "signup"
PASSWORD_RESET = "password_reset"  # noqa: S105 - a purpose label, not a secret
INVALID_CODE = "The code is incorrect or has expired. Request a new code if needed."


def invalid_code() -> DomainValidationError:
    return DomainValidationError(INVALID_CODE, code="invalid_code")


def require_delivery(db: AsyncSession, settings: Settings) -> None:
    """Codes need email. Outside local/test, refuse rather than issue undeliverable codes."""
    if not email_service.can_send(db) and not settings.is_development:
        raise ServiceUnavailableError(
            "Email delivery is not configured. Contact your system administrator.",
            code="email_unavailable",
        )


def cooldown_remaining(row: OneTimeCode, settings: Settings) -> int:
    ready_at = row.last_sent_at + timedelta(seconds=settings.otp_resend_cooldown_seconds)
    return max(0, ceil((ready_at - datetime.now(UTC)).total_seconds()))


def issue(row: OneTimeCode, *, purpose: str, subject: str, settings: Settings) -> str:
    """Put a fresh code on the row (replacing any previous one) and return it."""
    code = new_otp()
    now = datetime.now(UTC)
    row.code_hash = hash_otp(code, purpose=purpose, subject=subject, settings=settings)
    row.attempts = 0
    row.expires_at = now + timedelta(minutes=settings.otp_ttl_minutes)
    row.last_sent_at = now
    return code


def check(row: OneTimeCode, code: str, *, purpose: str, subject: str, settings: Settings) -> bool:
    """True if the code is right and still usable; a wrong guess uses up an attempt."""
    if row.expires_at <= datetime.now(UTC) or row.attempts >= settings.otp_max_attempts:
        return False
    if otp_matches(code, row.code_hash, purpose=purpose, subject=subject, settings=settings):
        return True
    row.attempts += 1
    return False


def send_code(
    db: AsyncSession, settings: Settings, *, to: str, subject: str, intro: str, code: str
) -> None:
    text = (
        f"{intro}\n\nYour code is: {code}\n\n"
        f"It expires in {settings.otp_ttl_minutes} minutes. If you did not ask for it, "
        "you can ignore this email."
    )
    if email_service.can_send(db):
        email_service.queue_message(db, to, subject, text)
    else:
        # Local development without SMTP only (require_delivery blocks this elsewhere).
        logger.warning("SMTP not configured; development %s code for %s: %s", subject, to, code)
