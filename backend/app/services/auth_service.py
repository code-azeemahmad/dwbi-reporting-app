"""Authentication: credential checks, sessions, refresh-token rotation (ADR-P002)."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AuthenticationError
from app.core.permissions import Principal, RoleGrant
from app.core.security import (
    create_access_token,
    hash_token,
    new_refresh_token,
    verify_password_or_dummy,
)
from app.models import Department, RefreshToken, Role, User, UserRole
from app.models.enums import RoleName
from app.schemas.auth import MeResponse, RoleGrantOut

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS = "Invalid email or password"


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def load_principal(db: AsyncSession, user_id: uuid.UUID) -> Principal | None:
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    rows = await db.execute(
        select(Role.name, UserRole.department_id)
        .join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id == user_id)
    )
    grants = tuple(RoleGrant(RoleName(name), dept) for name, dept in rows.all())
    return Principal(user=user, grants=grants)


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == normalize_email(email)))
    valid = verify_password_or_dummy(password, user.hashed_password if user else None)
    if user is None or not valid or not user.is_active:
        raise AuthenticationError(INVALID_CREDENTIALS, code="invalid_credentials")
    return user


async def _store_refresh_token(
    db: AsyncSession, user_id: uuid.UUID, family_id: uuid.UUID, settings: Settings
) -> tuple[RefreshToken, str]:
    token = new_refresh_token()
    row = RefreshToken(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=token.token_hash,
        family_id=family_id,
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(row)
    await db.flush()
    return row, token.raw


async def start_session(db: AsyncSession, user: User, settings: Settings) -> SessionTokens:
    _, raw = await _store_refresh_token(db, user.id, uuid.uuid4(), settings)
    await db.commit()
    return SessionTokens(create_access_token(user.id, settings), raw)


async def _revoke_family(db: AsyncSession, family_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def rotate_session(db: AsyncSession, raw_token: str, settings: Settings) -> SessionTokens:
    """Exchange a refresh token for a new pair. Reuse of a rotated token revokes the family."""
    current = await db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if current is None:
        raise AuthenticationError("Invalid session")
    now = datetime.now(UTC)
    if current.revoked_at is not None:
        if current.replaced_by_id is not None:
            logger.warning("refresh token reuse detected; revoking token family")
            await _revoke_family(db, current.family_id)
            await db.commit()
        raise AuthenticationError("Invalid session")
    if current.expires_at <= now:
        raise AuthenticationError("Session expired")
    user = await db.get(User, current.user_id)
    if user is None or not user.is_active:
        await _revoke_family(db, current.family_id)
        await db.commit()
        raise AuthenticationError("Invalid session")

    replacement, raw = await _store_refresh_token(db, user.id, current.family_id, settings)
    current.revoked_at = now
    current.replaced_by_id = replacement.id
    await db.commit()
    return SessionTokens(create_access_token(user.id, settings), raw)


async def end_session(db: AsyncSession, raw_token: str | None) -> None:
    if not raw_token:
        return
    current = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
    )
    if current is not None:
        await _revoke_family(db, current.family_id)
        await db.commit()


async def revoke_all_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Revoke every refresh token of a user (caller commits)."""
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def build_me(db: AsyncSession, principal: Principal) -> MeResponse:
    dept_ids = {g.department_id for g in principal.grants if g.department_id}
    names: dict[uuid.UUID, str] = {}
    if dept_ids:
        rows = await db.execute(
            select(Department.id, Department.name).where(Department.id.in_(dept_ids))
        )
        names = {dept_id: name for dept_id, name in rows.all()}
    user = principal.user
    return MeResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        roles=[
            RoleGrantOut(
                role=g.role,
                department_id=g.department_id,
                department_name=names.get(g.department_id) if g.department_id else None,
            )
            for g in principal.grants
        ],
    )
