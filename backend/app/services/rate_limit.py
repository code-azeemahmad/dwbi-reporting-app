"""Sliding-window limits on attempts, counted in the database (ADR-020).

Every backend process sees the same counts, and a restart does not reset them.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import RateLimitedError
from app.models import RateLimitHit

# Failed logins allowed per account (any IP) = per-IP-and-account limit x this factor.
ACCOUNT_LIMIT_FACTOR = 4
# Uses of the language model by everybody together = the limit per person x this factor.
AI_TOTAL_LIMIT_FACTOR = 10


@dataclass(frozen=True)
class RateLimit:
    name: str  # keeps the attempts of different limits apart
    max_attempts: int
    window_seconds: int

    def key_hash(self, subject: str) -> str:
        return hashlib.sha256(f"{self.name}|{subject}".encode()).hexdigest()


# A limit and whom it applies to, such as an email or an IP address.
Check = tuple[RateLimit, str]


async def check(db: AsyncSession, message: str, *checks: Check) -> bool:
    """Refuse when any limit is used up. Returns whether any attempts are on record."""
    hashes = [limit.key_hash(subject) for limit, subject in checks]
    rows = await db.execute(
        select(RateLimitHit.key_hash, func.count())
        .where(RateLimitHit.key_hash.in_(hashes), RateLimitHit.expires_at > datetime.now(UTC))
        .group_by(RateLimitHit.key_hash)
    )
    counts = {key: count for key, count in rows.all()}
    for (limit, _), key in zip(checks, hashes, strict=True):
        if counts.get(key, 0) >= limit.max_attempts:
            raise RateLimitedError(message)
    return bool(counts)


async def record(db: AsyncSession, *checks: Check) -> None:
    """Count one attempt against each limit, and commit: it counts even if the request fails."""
    now = datetime.now(UTC)
    # Skips rows another clean-up is already removing, so two never wait for each other.
    expired = (
        select(RateLimitHit.id)
        .where(RateLimitHit.expires_at <= now)
        .with_for_update(skip_locked=True)
    )
    await db.execute(delete(RateLimitHit).where(RateLimitHit.id.in_(expired)))
    db.add_all(
        RateLimitHit(
            key_hash=limit.key_hash(subject),
            expires_at=now + timedelta(seconds=limit.window_seconds),
        )
        for limit, subject in checks
    )
    await db.commit()


async def take(db: AsyncSession, message: str, *checks: Check) -> None:
    """Check and record as one step: parallel requests queue here, so none slips past."""
    for key in sorted(limit.key_hash(subject) for limit, subject in checks):
        await db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))
    await check(db, message, *checks)
    await record(db, *checks)


async def clear(db: AsyncSession, *checks: Check) -> None:
    """Forget the attempts, after a success (caller commits)."""
    hashes = [limit.key_hash(subject) for limit, subject in checks]
    await db.execute(delete(RateLimitHit).where(RateLimitHit.key_hash.in_(hashes)))
