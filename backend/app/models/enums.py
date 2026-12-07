"""Domain enumerations stored as constrained strings."""

from enum import StrEnum


class RoleName(StrEnum):
    TEACHER = "teacher"
    CONVENIENCE_OFFICER = "convenience_officer"
    CHAIRMAN = "chairman"
    SYSTEM_ADMIN = "system_admin"
    MAINTENANCE_STAFF = "maintenance_staff"


class IssueStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    ASSIGNED = "assigned"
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


class CommentVisibility(StrEnum):
    INTERNAL = "internal"
    REPORTER_VISIBLE = "reporter_visible"


def sql_in(enum_cls: type[StrEnum]) -> str:
    """Render enum values for a CHECK constraint: 'a', 'b', ..."""
    return ", ".join(f"'{member.value}'" for member in enum_cls)
