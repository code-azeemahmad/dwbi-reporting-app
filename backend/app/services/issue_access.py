"""Issue visibility and per-issue capabilities.

Every issue read/write goes through `visible_issues_clause` or `load_issue_for`, so
department isolation and reporter privacy are enforced in one place. Inaccessible
issues are reported as 404 (not 403) so issue IDs cannot be probed.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, exists, false, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.permissions import Principal
from app.models import Issue, IssueAssignment, IssueCategory
from app.models.enums import DONE_STATUSES, TERMINAL_STATUSES, IssuePriority, IssueStatus, RoleName
from app.services.workflow import ActorContext, IssueContext


def visible_issues_clause(principal: Principal) -> ColumnElement[bool]:
    if principal.is_admin:
        return true()
    clauses: list[ColumnElement[bool]] = [Issue.created_by == principal.id]
    managed = principal.managed_departments()
    if managed:
        clauses.append(Issue.department_id.in_(managed))
    maintained = principal.departments_with(RoleName.MAINTENANCE_STAFF)
    if maintained:
        assigned_to_me = exists(
            select(IssueAssignment.id).where(
                IssueAssignment.issue_id == Issue.id,
                IssueAssignment.assigned_to == principal.id,
                IssueAssignment.unassigned_at.is_(None),  # reassigned staff lose access
            )
        )
        clauses.append(and_(Issue.department_id.in_(maintained), assigned_to_me))
    return or_(*clauses) if clauses else false()


async def current_assignment(db: AsyncSession, issue_id: uuid.UUID) -> IssueAssignment | None:
    return await db.scalar(
        select(IssueAssignment)
        .where(IssueAssignment.issue_id == issue_id, IssueAssignment.unassigned_at.is_(None))
        .order_by(IssueAssignment.assigned_at.desc())
        .limit(1)
    )


@dataclass(frozen=True)
class IssueAccess:
    """The acting user's relationship to one issue."""

    issue: Issue
    category: IssueCategory
    principal: Principal
    is_reporter: bool
    is_officer: bool
    is_chairman: bool
    is_current_assignee: bool

    @property
    def is_manager(self) -> bool:
        return self.is_officer or self.is_chairman

    @property
    def is_admin_viewer(self) -> bool:
        return self.principal.is_admin and not self.is_manager

    @property
    def sees_internal(self) -> bool:
        return self.is_manager or self.is_current_assignee or self.principal.is_admin

    @property
    def status(self) -> IssueStatus:
        return IssueStatus(self.issue.status)

    @property
    def is_open(self) -> bool:
        return self.status not in TERMINAL_STATUSES

    def actor(self) -> ActorContext:
        return ActorContext(
            is_officer=self.is_officer,
            is_chairman=self.is_chairman,
            is_current_assignee=self.is_current_assignee,
            is_reporter=self.is_reporter,
        )

    def workflow_issue(self) -> IssueContext:
        return IssueContext(
            status=self.status,
            requires_chairman_approval=self.category.is_financial
            or self.issue.priority == IssuePriority.CRITICAL,
        )

    @property
    def can_comment(self) -> bool:
        return self.is_open and (self.is_manager or self.is_reporter or self.is_current_assignee)

    @property
    def can_edit_details(self) -> bool:
        """Reporter may edit content until review starts."""
        return self.is_reporter and self.status == IssueStatus.SUBMITTED

    @property
    def can_manage(self) -> bool:
        return self.is_manager and self.status not in DONE_STATUSES

    @property
    def can_add_images(self) -> bool:
        if self.is_reporter and self.status in (IssueStatus.SUBMITTED, IssueStatus.UNDER_REVIEW):
            return True
        if self.is_current_assignee and self.status in (
            IssueStatus.ASSIGNED,
            IssueStatus.IN_PROGRESS,
        ):
            return True
        return self.can_manage

    @property
    def can_add_documents(self) -> bool:
        """Supporting PDFs: financial issues only; the reporter until review ends."""
        if not self.category.is_financial:
            return False
        if self.is_reporter and self.status in (IssueStatus.SUBMITTED, IssueStatus.UNDER_REVIEW):
            return True
        return self.can_manage

    @property
    def can_assign(self) -> bool:
        return self.is_manager and self.status in (
            IssueStatus.APPROVED,
            IssueStatus.ASSIGNED,
            IssueStatus.IN_PROGRESS,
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
    category = await db.get(IssueCategory, issue.category_id)
    assert category is not None  # noqa: S101 - FK guarantees existence
    assignment = await current_assignment(db, issue.id)
    return IssueAccess(
        issue=issue,
        category=category,
        principal=principal,
        is_reporter=issue.created_by == principal.id,
        is_officer=principal.has_role_in(issue.department_id, RoleName.CONVENIENCE_OFFICER),
        is_chairman=principal.has_role_in(issue.department_id, RoleName.CHAIRMAN),
        is_current_assignee=assignment is not None and assignment.assigned_to == principal.id,
    )
