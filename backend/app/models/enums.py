"""Domain enumerations stored as constrained strings."""

from collections.abc import Iterable
from enum import StrEnum


class RoleName(StrEnum):
    TEACHER = "teacher"
    CHAIRMAN = "chairman"
    SYSTEM_ADMIN = "system_admin"


class IssueStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


# The assignment step was removed (ADR-014), but the status history is append-only, so
# older entries still carry this value.
LEGACY_ASSIGNED = "assigned"
HISTORY_STATUSES = (*(s.value for s in IssueStatus), LEGACY_ASSIGNED)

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
    """Issue fields whose changes are kept, besides the status."""

    PRIORITY = "priority"
    CATEGORY = "category"


class CommentVisibility(StrEnum):
    INTERNAL = "internal"
    REPORTER_VISIBLE = "reporter_visible"


def sql_in(values: Iterable[str]) -> str:
    """Render enum members or plain strings for a CHECK constraint: 'a', 'b', ..."""
    return ", ".join(f"'{value!s}'" for value in values)
