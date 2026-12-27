import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import RoleName, sql_in
from app.models.mixins import CreatedAt, Timestamps, UUIDPrimaryKey

# `roles.id` of the chairman, as inserted by the first migration. The "one chairman per
# department" index needs a constant; its migration refuses to run if the id differs.
CHAIRMAN_ROLE_ID = 3


class User(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "users"

    full_name: Mapped[str] = mapped_column(String(200))
    # Stored lower-cased; uniqueness is therefore case-insensitive.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="raise"
    )

    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (CheckConstraint(f"name IN ({sql_in(RoleName)})", name="name_valid"),)


class UserRole(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), index=True)
    # NULL only for system-wide roles (system administrator).
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )

    user: Mapped[User] = relationship(back_populates="role_assignments", lazy="raise")
    role: Mapped[Role] = relationship(lazy="raise")

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "role_id",
            "department_id",
            name="uq_user_roles_user_role_department",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_user_roles_department_role", "department_id", "role_id"),
        Index(
            "uq_user_roles_one_chairman_per_department",
            "department_id",
            unique=True,
            postgresql_where=text(f"role_id = {CHAIRMAN_ROLE_ID}"),
        ),
    )


class RefreshToken(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="SET NULL"), index=True
    )
    # Session (token family) details, carried forward on every rotation.
    session_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    user_agent: Mapped[str | None] = mapped_column(String(255))
    ip_address: Mapped[str | None] = mapped_column(String(45))
