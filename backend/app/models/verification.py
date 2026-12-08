"""One-time email codes: pending self sign-ups and password resets (ADR-012).

Only a keyed hash of each code is stored. A pending sign-up is not a user: the users row
is created when the code is verified, so unverified addresses never reach the app.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAt, UUIDPrimaryKey


class OneTimeCode:
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PendingSignup(UUIDPrimaryKey, CreatedAt, OneTimeCode, Base):
    __tablename__ = "pending_signups"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    hashed_password: Mapped[str] = mapped_column(String(255))
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), index=True
    )

    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)


class PasswordResetCode(UUIDPrimaryKey, CreatedAt, OneTimeCode, Base):
    __tablename__ = "password_reset_codes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
