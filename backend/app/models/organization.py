import uuid

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class Department(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "departments"

    name: Mapped[str] = mapped_column(String(200), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Lower-case email domains (e.g. "uet.edu.pk") whose owners may sign up as teachers
    # of this department. Empty means self sign-up is closed for the department.
    email_domains: Mapped[list[str]] = mapped_column(
        ARRAY(String(253)), default=list, server_default=text("'{}'")
    )

    __table_args__ = (CheckConstraint("code = upper(code)", name="code_uppercase"),)


class Building(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "buildings"

    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    __table_args__ = (UniqueConstraint("department_id", "name"),)


class Floor(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "floors"

    building_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("buildings.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    floor_number: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    __table_args__ = (UniqueConstraint("building_id", "floor_number"),)


class Room(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "rooms"

    floor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("floors.id", ondelete="RESTRICT"), index=True
    )
    room_number: Mapped[str] = mapped_column(String(50))
    room_name: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    __table_args__ = (UniqueConstraint("floor_id", "room_number"),)


class IssueCategory(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "issue_categories"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_financial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Ready-made text the report form fills in when this category is picked (editable).
    template_title: Mapped[str | None] = mapped_column(String(200))
    template_description: Mapped[str | None] = mapped_column(Text)
