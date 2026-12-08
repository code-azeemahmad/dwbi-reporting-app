"""Teacher self sign-up with a university email verified by a one-time code (ADR-012).

A department lists the email domains it accepts. Signing up stores a pending sign-up
and emails a code; the users row (with the Teacher role in the chosen department) is
created only when the code is verified. Responses never reveal whether an address
already has an account: the owner of an existing account is emailed instead.
"""

import uuid

from sqlalchemy import any_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainValidationError, RateLimitedError
from app.core.security import hash_password
from app.models import Department, PendingSignup, Role, User, UserRole
from app.models.enums import RoleName
from app.schemas.auth import CodeSentResponse, SignupDepartmentOut, SignupRequest
from app.services import email_service, otp_service
from app.services.auth_service import normalize_email
from app.services.db_utils import flush_or_conflict

ACCOUNT_EXISTS = "An account with this email already exists. Sign in instead."
DOMAIN_NOT_ACCEPTED = "This department does not accept sign-ups from that email domain."


def email_domain(email: str) -> str:
    return normalize_email(email).rpartition("@")[2]


async def departments_for_email(db: AsyncSession, email: str) -> list[SignupDepartmentOut]:
    """Active departments that accept sign-ups from the email's domain."""
    domain = email_domain(email)
    if not domain:
        return []
    rows = await db.scalars(
        select(Department)
        .where(Department.is_active.is_(True), any_(Department.email_domains) == domain)
        .order_by(Department.name)
    )
    return [SignupDepartmentOut(id=d.id, name=d.name) for d in rows]


async def _accepting_department(
    db: AsyncSession, department_id: uuid.UUID, email: str
) -> Department:
    dept = await db.get(Department, department_id)
    if dept is None or not dept.is_active or email_domain(email) not in dept.email_domains:
        raise DomainValidationError(DOMAIN_NOT_ACCEPTED, code="email_domain_not_accepted")
    return dept


def code_sent(email: str, settings: Settings) -> CodeSentResponse:
    return CodeSentResponse(
        email=email,
        expires_in_seconds=settings.otp_ttl_minutes * 60,
        resend_after_seconds=settings.otp_resend_cooldown_seconds,
    )


def too_soon(seconds: int) -> RateLimitedError:
    return RateLimitedError(
        f"Please wait {seconds} seconds before requesting another code.",
        details={"resend_after_seconds": seconds},
    )


def _send_signup_code(db: AsyncSession, settings: Settings, email: str, code: str) -> None:
    otp_service.send_code(
        db,
        settings,
        to=email,
        subject="Your Facility Issues verification code",
        intro="Use this code to verify your email and finish creating your account.",
        code=code,
    )


async def _pending_for_update(db: AsyncSession, email: str) -> PendingSignup | None:
    return await db.scalar(
        select(PendingSignup).where(PendingSignup.email == email).with_for_update()
    )


async def start_signup(
    db: AsyncSession, settings: Settings, data: SignupRequest
) -> CodeSentResponse:
    email = normalize_email(data.email)
    await _accepting_department(db, data.department_id, email)
    otp_service.require_delivery(db, settings)

    if await db.scalar(select(User.id).where(User.email == email)) is not None:
        email_service.queue_message(
            db,
            email,
            "Someone tried to sign up with your email",
            "Someone tried to create a Facility Issues account with this email, but you "
            "already have one. Sign in, or reset your password from the sign-in page: "
            f"{email_service.app_link(db, '/forgot-password')}",
        )
        await db.commit()
        return code_sent(email, settings)

    pending = await _pending_for_update(db, email)
    if pending is None:
        pending = PendingSignup(email=email)
        db.add(pending)
    elif wait := otp_service.cooldown_remaining(pending, settings):
        raise too_soon(wait)
    # A pending sign-up proves nothing yet, so a new attempt may replace its details.
    pending.full_name = data.full_name
    pending.hashed_password = hash_password(data.password)
    pending.department_id = data.department_id
    code = otp_service.issue(pending, purpose=otp_service.SIGNUP, subject=email, settings=settings)
    _send_signup_code(db, settings, email, code)
    await flush_or_conflict(db, "A sign-up for this email is already in progress")
    await db.commit()
    return code_sent(email, settings)


async def resend_signup_code(db: AsyncSession, settings: Settings, email: str) -> CodeSentResponse:
    email = normalize_email(email)
    otp_service.require_delivery(db, settings)
    pending = await _pending_for_update(db, email)
    if pending is None:
        return code_sent(email, settings)  # same answer: reveals nothing
    if wait := otp_service.cooldown_remaining(pending, settings):
        raise too_soon(wait)
    code = otp_service.issue(pending, purpose=otp_service.SIGNUP, subject=email, settings=settings)
    _send_signup_code(db, settings, email, code)
    await db.commit()
    return code_sent(email, settings)


async def verify_signup(db: AsyncSession, settings: Settings, email: str, code: str) -> User:
    """Create the teacher account if the code matches. Wrong guesses are recorded."""
    email = normalize_email(email)
    pending = await _pending_for_update(db, email)
    if pending is None:
        raise otp_service.invalid_code()
    if not otp_service.check(
        pending, code, purpose=otp_service.SIGNUP, subject=email, settings=settings
    ):
        await db.commit()  # keep the used-up attempt
        raise otp_service.invalid_code()
    # The department may have closed sign-ups since the code was sent.
    await _accepting_department(db, pending.department_id, email)

    user = User(
        full_name=pending.full_name,
        email=email,
        hashed_password=pending.hashed_password,
        is_active=True,
    )
    db.add(user)
    await flush_or_conflict(db, ACCOUNT_EXISTS)
    teacher_role = await db.scalar(select(Role.id).where(Role.name == RoleName.TEACHER))
    db.add(UserRole(user_id=user.id, role_id=teacher_role, department_id=pending.department_id))
    await db.delete(pending)
    await db.commit()
    return user
