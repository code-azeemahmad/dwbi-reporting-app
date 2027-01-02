"""Issue visibility and per-issue capabilities.

Every issue read/write goes through `visible_issues_clause` or `load_issue_for`, so
department isolation and reporter privacy are enforced in one place. Inaccessible
issues are reported as 404 (not 403) so issue IDs cannot be probed.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, exists, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.permissions import Principal
from app.models import Issue, IssueAssignment, IssueCategory, Role, User, UserRole
from app.models.enums import (
    DONE_STATUSES,
    TERMINAL_STATUSES,
    CommentVisibility,
    IssueStatus,
    RoleName,
)
from app.services.workflow import ActorContext


def visible_issues_clause(principal: Principal) -> ColumnElement[bool]:
    if principal.is_admin:
        return true()
    allowed = [Issue.created_by == principal.id]
    if chaired := principal.departments_with(RoleName.CHAIRMAN):
        allowed.append(Issue.department_id.in_(chaired))
    if principal.is_maintenance_officer:
        allowed.append(assigned_to(principal.id))
    return or_(*allowed)


def assigned_to(officer_id: uuid.UUID) -> ColumnElement[bool]:
    """Issues this officer has now, including those they finished."""
    return exists().where(
        IssueAssignment.issue_id == Issue.id,
        IssueAssignment.officer_id == officer_id,
        IssueAssignment.ended_at.is_(None),
    )


def active_officers() -> Select[tuple[User]]:
    """People who can be given issues now."""
    return (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.name == RoleName.MAINTENANCE_OFFICER, User.is_active.is_(True))
    )


@dataclass(frozen=True)
class IssueAccess:
    """The acting user's relationship to one issue."""

    issue: Issue
    category: IssueCategory
    principal: Principal
    is_reporter: bool
    is_chairman: bool
    # The officer who has the issue now; None when nobody does.
    assignment: IssueAssignment | None = None
    # False once that officer has left or lost the role: they can no longer act or be told.
    officer_available: bool = False

    @property
    def officer_to_tell(self) -> uuid.UUID | None:
        if self.assignment is None or not self.officer_available:
            return None
        return self.assignment.officer_id

    @property
    def is_officer(self) -> bool:
        return (
            self.assignment is not None
            and self.principal.is_maintenance_officer
            and self.assignment.officer_id == self.principal.id
        )

    @property
    def sees_internal(self) -> bool:
        """Private notes: the department's chairman, and administrators (read-only)."""
        return self.is_chairman or self.principal.is_admin

    @property
    def sees_maintenance(self) -> bool:
        """What the chairman and the officer say to each other."""
        return self.sees_internal or self.is_officer

    @property
    def hidden_comments(self) -> frozenset[CommentVisibility]:
        hidden = set()
        if not self.sees_internal:
            hidden.add(CommentVisibility.INTERNAL)
        if not self.sees_maintenance:
            hidden.add(CommentVisibility.MAINTENANCE)
        return frozenset(hidden)

    @property
    def status(self) -> IssueStatus:
        return IssueStatus(self.issue.status)

    @property
    def is_open(self) -> bool:
        return self.status not in TERMINAL_STATUSES

    def actor(self) -> ActorContext:
        return ActorContext(
            is_chairman=self.is_chairman,
            is_reporter=self.is_reporter,
            is_officer=self.is_officer,
            has_officer=self.officer_available,
        )

    @property
    def can_comment(self) -> bool:
        return self.is_open and (self.is_chairman or self.is_reporter or self.is_officer)

    @property
    def can_comment_maintenance(self) -> bool:
        """Only while an officer has the issue: otherwise nobody would read it."""
        return self.is_open and self.officer_available and (self.is_chairman or self.is_officer)

    @property
    def can_assign(self) -> bool:
        """Send an approved issue to an officer, or move it to another one."""
        if not self.is_chairman:
            return False
        if self.status == IssueStatus.APPROVED:
            return True
        return self.assignment is not None and self.status not in DONE_STATUSES

    @property
    def can_update_workers(self) -> bool:
        return self.is_officer and self.status == IssueStatus.IN_PROGRESS

    @property
    def can_edit_details(self) -> bool:
        """Reporter may edit content until review starts."""
        return self.is_reporter and self.status == IssueStatus.SUBMITTED

    @property
    def can_manage(self) -> bool:
        return self.is_chairman and self.status not in DONE_STATUSES

    @property
    def can_add_images(self) -> bool:
        if self.is_reporter and self.status in (IssueStatus.SUBMITTED, IssueStatus.UNDER_REVIEW):
            return True
        return self.can_manage

    @property
    def can_add_documents(self) -> bool:
        """Supporting PDFs: financial issues only; the reporter until review ends."""
        return self.category.is_financial and self.can_add_images


async def active_assignment(db: AsyncSession, issue_id: uuid.UUID) -> IssueAssignment | None:
    return await db.scalar(
        select(IssueAssignment)
        .where(IssueAssignment.issue_id == issue_id, IssueAssignment.ended_at.is_(None))
        .execution_options(populate_existing=True)
    )


async def access_to(db: AsyncSession, principal: Principal, issue: Issue) -> IssueAccess:
    """What the user may do with an issue they have already been allowed to open."""
    category = await db.get(IssueCategory, issue.category_id)
    assert category is not None  # noqa: S101 - FK guarantees existence
    assignment = await active_assignment(db, issue.id)
    available = assignment is not None and await db.scalar(
        select(active_officers().where(User.id == assignment.officer_id).exists())
    )
    return IssueAccess(
        issue=issue,
        category=category,
        principal=principal,
        is_reporter=issue.created_by == principal.id,
        is_chairman=principal.is_chairman_of(issue.department_id),
        assignment=assignment,
        officer_available=bool(available),
    )


async def load_issue_for(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID, *, for_update: bool = False
) -> IssueAccess:
    stmt = select(Issue).where(Issue.id == issue_id, visible_issues_clause(principal))
    if for_update:
        stmt = stmt.with_for_update()
    issue = await db.scalar(stmt)
    if issue is None:
        raise NotFoundError("Issue not found")
    # The assignment is read after the issue is locked, so a change that was waited for counts.
    return await access_to(db, principal, issue)
