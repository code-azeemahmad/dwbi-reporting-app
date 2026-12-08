"""Forgot-password reset by one-time email code, and signed-in password change (ADR-012).

A reset signs the user out everywhere; a change keeps only the session that made it.
Either way the account owner gets an email saying the password changed. Requesting a
reset gives the same answer whether or not the address has an account.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainValidationError
from app.core.permissions import Principal
from app.core.security import hash_password, verify_password
from app.models import PasswordResetCode, User
from app.schemas.auth import CodeSentResponse
from app.services import auth_service, email_service, otp_service
from app.services.signup_service import code_sent

WRONG_CURRENT_PASSWORD = "Your current password is incorrect."  # noqa: S105
SAME_PASSWORD = "Choose a password different from your current one."  # noqa: S105


async def _active_user(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(
        select(User).where(
            User.email == auth_service.normalize_email(email), User.is_active.is_(True)
        )
    )


async def _reset_row_for_update(db: AsyncSession, user: User) -> PasswordResetCode | None:
    return await db.scalar(
        select(PasswordResetCode).where(PasswordResetCode.user_id == user.id).with_for_update()
    )


def _notify_changed(db: AsyncSession, user: User, how: str) -> None:
    email_service.queue_message(
        db,
        user.email,
        "Your Facility Issues password was changed",
        f"The password for your account was {how}. If this was not you, reset your "
        f"password now and contact your system administrator: "
        f"{email_service.app_link(db, '/forgot-password')}",
    )


async def request_reset(db: AsyncSession, settings: Settings, email: str) -> CodeSentResponse:
    otp_service.require_delivery(db, settings)
    response = code_sent(auth_service.normalize_email(email), settings)
    user = await _active_user(db, email)
    if user is None:
        return response
    row = await _reset_row_for_update(db, user)
    if row is None:
        row = PasswordResetCode(user_id=user.id)
        db.add(row)
    elif otp_service.cooldown_remaining(row, settings):
        return response  # silently: an error here would reveal that the account exists
    code = otp_service.issue(
        row, purpose=otp_service.PASSWORD_RESET, subject=str(user.id), settings=settings
    )
    otp_service.send_code(
        db,
        settings,
        to=user.email,
        subject="Your Facility Issues password reset code",
        intro="Use this code to choose a new password for your account.",
        code=code,
    )
    await db.commit()
    return response


async def reset_password(
    db: AsyncSession, settings: Settings, email: str, code: str, new_password: str
) -> None:
    user = await _active_user(db, email)
    row = await _reset_row_for_update(db, user) if user else None
    if user is None or row is None:
        raise otp_service.invalid_code()
    if not otp_service.check(
        row, code, purpose=otp_service.PASSWORD_RESET, subject=str(user.id), settings=settings
    ):
        await db.commit()  # keep the used-up attempt
        raise otp_service.invalid_code()
    user.hashed_password = hash_password(new_password)
    await db.delete(row)
    await auth_service.revoke_all_sessions(db, user.id)
    _notify_changed(db, user, "reset with an emailed code")
    await db.commit()


async def change_password(
    db: AsyncSession, principal: Principal, current_password: str, new_password: str
) -> None:
    user = principal.user
    if not verify_password(current_password, user.hashed_password):
        # 400-class, not 401: a wrong current password must not end the session.
        raise DomainValidationError(WRONG_CURRENT_PASSWORD, code="invalid_current_password")
    if verify_password(new_password, user.hashed_password):
        raise DomainValidationError(SAME_PASSWORD, code="password_unchanged")
    user.hashed_password = hash_password(new_password)
    await auth_service.revoke_all_sessions(db, user.id, keep=principal.session_id)
    _notify_changed(db, user, "changed from a signed-in session")
    await db.commit()
