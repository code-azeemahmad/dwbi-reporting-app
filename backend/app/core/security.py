"""Password hashing, JWT access tokens and opaque refresh tokens."""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings

_password_hash = PasswordHash.recommended()  # Argon2id

ACCESS_TOKEN_TYPE = "access"  # noqa: S105
REFRESH_TOKEN_BYTES = 48


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


# Used to equalise timing when the user does not exist.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def verify_password_or_dummy(password: str, hashed: str | None) -> bool:
    if hashed is None:
        _password_hash.verify(password, _DUMMY_HASH)
        return False
    return verify_password(password, hashed)


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID  # the refresh-token family the token was issued for


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID, settings: Settings) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": ACCESS_TOKEN_TYPE,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_ttl_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(
        payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str, settings: Settings) -> AccessClaims | None:
    """Return the claims of a valid access token, or None."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "sid"]},
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        return None
    try:
        return AccessClaims(uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"]))
    except (ValueError, TypeError, AttributeError):
        return None


@dataclass(frozen=True)
class NewRefreshToken:
    raw: str
    token_hash: str


def new_refresh_token() -> NewRefreshToken:
    raw = secrets.token_urlsafe(REFRESH_TOKEN_BYTES)
    return NewRefreshToken(raw=raw, token_hash=hash_token(raw))


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


OTP_DIGITS = 6


def new_otp() -> str:
    """A uniformly random numeric one-time code, e.g. "042917"."""
    return f"{secrets.randbelow(10**OTP_DIGITS):0{OTP_DIGITS}d}"


def hash_otp(code: str, *, purpose: str, subject: str, settings: Settings) -> str:
    """Keyed hash: a leaked table cannot be brute-forced over the small code space."""
    key = settings.jwt_secret.get_secret_value().encode()
    message = f"{purpose}:{subject}:{code}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def otp_matches(
    code: str, expected_hash: str, *, purpose: str, subject: str, settings: Settings
) -> bool:
    candidate = hash_otp(code, purpose=purpose, subject=subject, settings=settings)
    return hmac.compare_digest(candidate, expected_hash)
