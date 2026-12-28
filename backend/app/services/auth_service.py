"""Authentication: credential checks, sessions, refresh-token rotation (ADR-P002, ADR-012).

A session is a refresh-token family. Every access token names its session, and a request
is only authenticated while that session is live, so signing out (here or from another
device) and password changes take effect immediately rather than at token expiry.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AuthenticationError, NotFoundError
from app.core.permissions import Principal, RoleGrant
from app.core.security import (
    AccessClaims,
    create_access_token,
    hash_token,
    new_refresh_token,
    verify_password_or_dummy,
)
from app.models import Department, RefreshToken, Role, User, UserRole
from app.models.enums import RoleName
from app.schemas.auth import MeResponse, RoleGrantOut, SessionOut

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS = "Invalid email or password"


USER_AGENT_MAX = 255
IP_MAX = 45
# Two tabs can send the same refresh token at once; within this time the later one is
# taken for a second tab, not for a stolen token.
REFRESH_REUSE_GRACE = timedelta(seconds=10)


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str | None  # None: the browser already received the newer one


@dataclass(frozen=True)
class ClientInfo:
    """Where a session is used from; shown to the user on their sessions page."""

    user_agent: str | None = None
    ip_address: str | None = None

    @classmethod
    def of(cls, user_agent: str | None, ip_address: str | None) -> "ClientInfo":
        return cls(
            user_agent=(user_agent or "")[:USER_AGENT_MAX] or None,
            ip_address=(ip_address or "")[:IP_MAX] or None,
        )


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _live(now: datetime):
    return (RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > now)


async def session_is_live(db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID) -> bool:
    found = await db.scalar(
        select(RefreshToken.id)
        .where(
            RefreshToken.family_id == session_id,
            RefreshToken.user_id == user_id,
            *_live(datetime.now(UTC)),
        )
        .limit(1)
    )
    return found is not None


async def load_principal(
    db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID | None = None
) -> Principal | None:
    """The active user with their grants; with session_id, only while that session is live.

    One query (user, session check and grants together): this runs on every
    authenticated request, so each extra database round-trip is felt on every page.
    """
    query = (
        select(User, Role.name, UserRole.department_id)
        .outerjoin(UserRole, UserRole.user_id == User.id)
        .outerjoin(Role, Role.id == UserRole.role_id)
        .where(User.id == user_id, User.is_active.is_(True))
    )
    if session_id is not None:
        live_session = (
            select(RefreshToken.id)
            .where(
                RefreshToken.family_id == session_id,
                RefreshToken.user_id == User.id,
                *_live(datetime.now(UTC)),
            )
            .exists()
        )
        query = query.where(live_session)
    rows = (await db.execute(query)).all()
    if not rows:
        return None
    grants = tuple(RoleGrant(RoleName(name), dept) for _, name, dept in rows if name is not None)
    return Principal(user=rows[0][0], grants=grants, session_id=session_id)


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == normalize_email(email)))
    valid = verify_password_or_dummy(password, user.hashed_password if user else None)
    if user is None or not valid or not user.is_active:
        raise AuthenticationError(INVALID_CREDENTIALS, code="invalid_credentials")
    return user


async def _store_refresh_token(
    db: AsyncSession,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    started_at: datetime,
    client: ClientInfo,
    settings: Settings,
) -> tuple[RefreshToken, str]:
    token = new_refresh_token()
    now = datetime.now(UTC)
    # Idle timeout slides with use; the absolute lifetime never moves.
    expires_at = min(
        now + timedelta(hours=settings.session_idle_timeout_hours),
        started_at + timedelta(days=settings.refresh_token_ttl_days),
    )
    row = RefreshToken(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=token.token_hash,
        family_id=family_id,
        expires_at=expires_at,
        session_started_at=started_at,
        user_agent=client.user_agent,
        ip_address=client.ip_address,
    )
    db.add(row)
    await db.flush()
    return row, token.raw


async def start_session(
    db: AsyncSession, user: User, settings: Settings, client: ClientInfo | None = None
) -> SessionTokens:
    family_id = uuid.uuid4()
    _, raw = await _store_refresh_token(
        db, user.id, family_id, datetime.now(UTC), client or ClientInfo(), settings
    )
    await db.commit()
    return SessionTokens(create_access_token(user.id, family_id, settings), raw)


async def _revoke_family(db: AsyncSession, family_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def rotate_session(
    db: AsyncSession, raw_token: str, settings: Settings, client: ClientInfo | None = None
) -> SessionTokens:
    """Exchange a refresh token for a new pair. Reuse of a rotated token revokes the family.

    Right after the rotation it counts as a second tab, which gets an access token only.
    """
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
            just_rotated = now - current.revoked_at <= REFRESH_REUSE_GRACE
            if just_rotated and await session_is_live(db, current.user_id, current.family_id):
                logger.info("refresh token reused right after rotation; access token only")
                access = create_access_token(current.user_id, current.family_id, settings)
                return SessionTokens(access, None)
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

    replacement, raw = await _store_refresh_token(
        db,
        user.id,
        current.family_id,
        current.session_started_at,
        client or ClientInfo(current.user_agent, current.ip_address),
        settings,
    )
    current.revoked_at = now
    current.replaced_by_id = replacement.id
    await db.commit()
    return SessionTokens(create_access_token(user.id, current.family_id, settings), raw)


async def end_session(
    db: AsyncSession, raw_token: str | None, access_claims: AccessClaims | None = None
) -> None:
    """Revoke the session named by the refresh cookie, or failing that by the access token.

    The access-token fallback matters when only the access cookie is sent (for example a
    client whose refresh cookie path did not match): sign-out must still end the session.
    """
    family_ids: set[uuid.UUID] = set()
    if raw_token:
        current = await db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
        )
        if current is not None:
            family_ids.add(current.family_id)
    if access_claims is not None:
        owned = await db.scalar(
            select(RefreshToken.family_id)
            .where(
                RefreshToken.family_id == access_claims.session_id,
                RefreshToken.user_id == access_claims.user_id,
            )
            .limit(1)
        )
        if owned is not None:
            family_ids.add(owned)
    if not family_ids:
        return
    for family_id in family_ids:
        await _revoke_family(db, family_id)
    await db.commit()


async def revoke_all_sessions(
    db: AsyncSession, user_id: uuid.UUID, *, keep: uuid.UUID | None = None
) -> None:
    """Revoke every session of a user, except `keep` if given (caller commits)."""
    stmt = update(RefreshToken).where(
        RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
    )
    if keep is not None:
        stmt = stmt.where(RefreshToken.family_id != keep)
    await db.execute(stmt.values(revoked_at=datetime.now(UTC)))


async def list_sessions(db: AsyncSession, principal: Principal) -> list[SessionOut]:
    """The user's live sessions, most recently used first. One live token per family."""
    rows = await db.scalars(
        select(RefreshToken)
        .where(RefreshToken.user_id == principal.id, *_live(datetime.now(UTC)))
        .order_by(RefreshToken.created_at.desc())
    )
    return [
        SessionOut(
            id=row.family_id,
            started_at=row.session_started_at,
            last_used_at=row.created_at,
            expires_at=row.expires_at,
            user_agent=row.user_agent,
            ip_address=row.ip_address,
            current=row.family_id == principal.session_id,
        )
        for row in rows
    ]


async def revoke_session(db: AsyncSession, principal: Principal, session_id: uuid.UUID) -> None:
    """Sign out one of the caller's own sessions. Other users' sessions are 'not found'."""
    if not await session_is_live(db, principal.id, session_id):
        raise NotFoundError("Session not found")
    await _revoke_family(db, session_id)
    await db.commit()


async def revoke_other_sessions(db: AsyncSession, principal: Principal) -> None:
    await revoke_all_sessions(db, principal.id, keep=principal.session_id)
    await db.commit()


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
