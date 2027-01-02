from app.schemas.common import Schema
from app.schemas.issue import IssueListItem


class CountItem(Schema):
    key: str
    label: str
    count: int


class TeacherDashboard(Schema):
    total: int
    pending: int
    in_progress: int
    resolved: int
    closed_without_action: int
    recent: list[IssueListItem]


class ManagementDashboard(Schema):
    total: int
    new: int
    under_review: int
    approved: int
    # With a maintenance officer who has not started yet.
    assigned: int
    in_progress: int
    critical_open: int
    delayed: int
    recent: list[IssueListItem]


class TrendPoint(Schema):
    month: str
    reported: int
    resolved: int


class ChairmanDashboard(Schema):
    total: int
    open: int
    resolved: int
    delayed_count: int
    average_resolution_days: float | None
    by_status: list[CountItem]
    by_priority: list[CountItem]
    by_category: list[CountItem]
    by_room: list[CountItem]
    trend: list[TrendPoint]
    critical_unresolved: list[IssueListItem]
    delayed: list[IssueListItem]
    recent: list[IssueListItem]


class MaintenanceDashboard(Schema):
    """One officer's own jobs."""

    new: int
    in_progress: int
    delayed: int
    finished: int
    # On all running jobs together.
    workers: int
    # Unfinished jobs, oldest first.
    jobs: list[IssueListItem]


class AdminDashboard(Schema):
    users: int
    active_users: int
    departments: int
    # Active departments where nobody can handle issues.
    departments_without_chairman: int
    buildings: int
    floors: int
    rooms: int
    categories: int
    issues: int
