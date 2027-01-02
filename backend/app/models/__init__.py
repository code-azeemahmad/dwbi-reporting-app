"""ORM models. Every model module is imported here so Alembic autogenerate can discover it."""

from app.models.issue import (
    Issue,
    IssueAssignment,
    IssueChange,
    IssueComment,
    IssueCounter,
    IssueDocument,
    IssueImage,
    IssueStatusHistory,
    Upload,
)
from app.models.notification import Notification
from app.models.organization import Building, Department, Floor, IssueCategory, Room
from app.models.rate_limit import RateLimitHit
from app.models.user import RefreshToken, Role, User, UserRole
from app.models.verification import PasswordResetCode, PendingSignup

__all__ = [
    "Building",
    "Department",
    "Floor",
    "Issue",
    "IssueAssignment",
    "IssueCategory",
    "IssueChange",
    "IssueComment",
    "IssueCounter",
    "IssueDocument",
    "IssueImage",
    "IssueStatusHistory",
    "Notification",
    "PasswordResetCode",
    "PendingSignup",
    "RateLimitHit",
    "RefreshToken",
    "Role",
    "Room",
    "Upload",
    "User",
    "UserRole",
]
