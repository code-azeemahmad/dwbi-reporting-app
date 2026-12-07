import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import CommentVisibility, IssuePriority, IssueStatus, sql_in
from app.models.mixins import CreatedAt, Timestamps, UUIDPrimaryKey


class Issue(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "issues"

    issue_number: Mapped[str] = mapped_column(String(40), unique=True)
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="RESTRICT"), index=True
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("floors.id", ondelete="RESTRICT"), index=True
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"), index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issue_categories.id", ondelete="RESTRICT"), index=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)

    # Financial request fields (only for categories flagged is_financial).
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    requested_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    justification: Mapped[str | None] = mapped_column(Text)

    duplicate_of_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("issues.id", ondelete="SET NULL"), index=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(f"priority IN ({sql_in(IssuePriority)})", name="priority_valid"),
        CheckConstraint(f"status IN ({sql_in(IssueStatus)})", name="status_valid"),
        CheckConstraint(
            "estimated_cost IS NULL OR estimated_cost >= 0", name="estimated_cost_nonneg"
        ),
        CheckConstraint(
            "requested_budget IS NULL OR requested_budget >= 0", name="requested_budget_nonneg"
        ),
        CheckConstraint("room_id IS NULL OR floor_id IS NOT NULL", name="room_requires_floor"),
        CheckConstraint(
            "floor_id IS NULL OR building_id IS NOT NULL", name="floor_requires_building"
        ),
        CheckConstraint("duplicate_of_id IS NULL OR duplicate_of_id <> id", name="not_self_dup"),
        Index("ix_issues_department_status_created", "department_id", "status", "created_at"),
        Index("ix_issues_created_at", "created_at"),
    )


class IssueCounter(Base):
    """Per-department, per-year sequence for human-readable issue numbers."""

    __tablename__ = "issue_counters"

    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True
    )
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer)


class Upload(UUIDPrimaryKey, CreatedAt, Base):
    """A verified object uploaded by a user, pending attachment to an issue (ADR-P001)."""

    __tablename__ = "uploads"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    object_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    file_size: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    attached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issue_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("issues.id", ondelete="SET NULL"), index=True
    )


class IssueImage(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "issue_images"

    issue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    object_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    file_size: Mapped[int] = mapped_column(BigInteger)


class IssueDocument(UUIDPrimaryKey, CreatedAt, Base):
    """A supporting PDF (quotation, invoice) on a financial issue."""

    __tablename__ = "issue_documents"

    issue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    object_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    file_size: Mapped[int] = mapped_column(BigInteger)


class IssueComment(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "issue_comments"

    issue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    content: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        CheckConstraint(f"visibility IN ({sql_in(CommentVisibility)})", name="visibility_valid"),
    )


class IssueStatusHistory(UUIDPrimaryKey, CreatedAt, Base):
    """Append-only audit trail of status transitions."""

    __tablename__ = "issue_status_history"

    issue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    changed_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(f"new_status IN ({sql_in(IssueStatus)})", name="new_status_valid"),
    )


class IssueAssignment(UUIDPrimaryKey, Base):
    """Assignment history; a new row is added on every (re)assignment."""

    __tablename__ = "issue_assignments"

    issue_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    assigned_to: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    assigned_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    notes: Mapped[str | None] = mapped_column(Text)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Set when the assignee resolves the work.
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the assignment is superseded by a reassignment.
    unassigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
