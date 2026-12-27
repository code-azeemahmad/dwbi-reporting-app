"""Issue visibility and per-issue capabilities.

Every issue read/write goes through `visible_issues_clause` or `load_issue_for`, so
department isolation and reporter privacy are enforced in one place. Inaccessible
issues are reported as 404 (not 403) so issue IDs cannot be probed.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.permissions import Principal
from app.models import Issue, IssueCategory
from app.models.enums import DONE_STATUSES, TERMINAL_STATUSES, IssueStatus, RoleName
from app.services.workflow import ActorContext


def visible_issues_clause(principal: Principal) -> ColumnElement[bool]:
    if principal.is_admin:
        return true()
    own = Issue.created_by == principal.id
    chaired = principal.departments_with(RoleName.CHAIRMAN)
    return or_(own, Issue.department_id.in_(chaired)) if chaired else own


@dataclass(frozen=True)
class IssueAccess:
    """The acting user's relationship to one issue."""

    issue: Issue
    category: IssueCategory
    principal: Principal
    is_reporter: bool
    is_chairman: bool

    @property
    def sees_internal(self) -> bool:
        """Private notes: the department's chairman, and administrators (read-only)."""
        return self.is_chairman or self.principal.is_admin

    @property
    def status(self) -> IssueStatus:
        return IssueStatus(self.issue.status)

    @property
    def is_open(self) -> bool:
        return self.status not in TERMINAL_STATUSES

    def actor(self) -> ActorContext:
        return ActorContext(is_chairman=self.is_chairman, is_reporter=self.is_reporter)

    @property
    def can_comment(self) -> bool:
        return self.is_open and (self.is_chairman or self.is_reporter)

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
    return IssueAccess(
        issue=issue,
        category=category,
        principal=principal,
        is_reporter=issue.created_by == principal.id,
        is_chairman=principal.is_chairman_of(issue.department_id),
    )
