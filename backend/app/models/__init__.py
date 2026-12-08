"""ORM models. Every model module is imported here so Alembic autogenerate can discover it."""

from app.models.issue import (
    Issue,
    IssueAssignment,
    IssueComment,
    IssueCounter,
    IssueDocument,
    IssueImage,
    IssueStatusHistory,
    Upload,
)
from app.models.notification import Notification
from app.models.organization import Building, Department, Floor, IssueCategory, Room
from app.models.user import RefreshToken, Role, User, UserRole
from app.models.verification import PasswordResetCode, PendingSignup

__all__ = [
    "Building",
    "Department",
    "Floor",
    "Issue",
    "IssueAssignment",
    "IssueCategory",
    "IssueComment",
    "IssueCounter",
    "IssueDocument",
    "IssueImage",
    "IssueStatusHistory",
    "Notification",
    "PasswordResetCode",
    "PendingSignup",
    "RefreshToken",
    "Role",
    "Room",
    "Upload",
    "User",
    "UserRole",
]
