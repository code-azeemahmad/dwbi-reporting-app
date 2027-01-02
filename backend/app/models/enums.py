"""Domain enumerations stored as constrained strings."""

from collections.abc import Iterable
from enum import StrEnum


class RoleName(StrEnum):
    TEACHER = "teacher"
    CHAIRMAN = "chairman"
    SYSTEM_ADMIN = "system_admin"
    MAINTENANCE_OFFICER = "maintenance_officer"


# Roles that belong to no department: the administrator and the central maintenance office.
SYSTEM_WIDE_ROLES = frozenset({RoleName.SYSTEM_ADMIN, RoleName.MAINTENANCE_OFFICER})


class IssueStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    ASSIGNED = "assigned"  # with a maintenance officer, work not started (ADR-024)
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


TERMINAL_STATUSES = frozenset({IssueStatus.CLOSED, IssueStatus.REJECTED, IssueStatus.DUPLICATE})
DONE_STATUSES = frozenset({IssueStatus.RESOLVED, *TERMINAL_STATUSES})


class IssuePriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


PRIORITY_RANK = {
    IssuePriority.LOW: 1,
    IssuePriority.MEDIUM: 2,
    IssuePriority.HIGH: 3,
    IssuePriority.CRITICAL: 4,
}


class TrackedField(StrEnum):
    """Issue fields whose changes are kept, besides the status (the last two: its assignment)."""

    PRIORITY = "priority"
    CATEGORY = "category"
    OFFICER = "officer"
    WORKERS = "workers"


class CommentVisibility(StrEnum):
    INTERNAL = "internal"
    REPORTER_VISIBLE = "reporter_visible"
    MAINTENANCE = "maintenance"  # the chairman and the maintenance officer


def sql_in(values: Iterable[str]) -> str:
    """Render enum members or plain strings for a CHECK constraint: 'a', 'b', ..."""
    return ", ".join(f"'{value!s}'" for value in values)
