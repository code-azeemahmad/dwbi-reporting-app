"""Issue comments with internal / reporter-visible visibility."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import PermissionDeniedError
from app.core.permissions import Principal
from app.models import IssueComment, User
from app.models.enums import CommentVisibility
from app.schemas.issue import CommentCreate, CommentOut, PersonRef
from app.services import notification_service as notes
from app.services.issue_access import current_assignment, load_issue_for


async def list_comments(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID
) -> list[CommentOut]:
    access = await load_issue_for(db, principal, issue_id)
    stmt = (
        select(IssueComment, User)
        .join(User, User.id == IssueComment.user_id)
        .where(IssueComment.issue_id == issue_id)
        .order_by(IssueComment.created_at.asc(), IssueComment.id)
    )
    if not access.sees_internal:
        stmt = stmt.where(IssueComment.visibility == CommentVisibility.REPORTER_VISIBLE)
    rows = await db.execute(stmt)
    return [
        CommentOut(
            id=c.id,
            content=c.content,
            visibility=c.visibility,
            author=PersonRef.model_validate(u),
            created_at=c.created_at,
        )
        for c, u in rows.all()
    ]


async def add_comment(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID, data: CommentCreate
) -> CommentOut:
    access = await load_issue_for(db, principal, issue_id)
    if not access.can_comment:
        raise PermissionDeniedError("You cannot comment on this issue")
    internal = data.visibility == CommentVisibility.INTERNAL
    if internal and not (access.is_manager or access.is_current_assignee):
        raise PermissionDeniedError("Only staff can post internal comments")
    if not internal and not (access.is_manager or access.is_reporter):
        # Maintenance staff communicate with the reporter through management (ADR-P003).
        raise PermissionDeniedError("Only management can post reporter-visible comments")

    comment = IssueComment(
        issue_id=issue_id, user_id=principal.id, content=data.content, visibility=data.visibility
    )
    db.add(comment)
    issue = access.issue
    staff = await notes.department_managers(db, issue.department_id)
    assignment = await current_assignment(db, issue_id)
    if assignment is not None:
        staff.add(assignment.assigned_to)
    # Internal comments never notify a reporter who is not staff on this issue.
    recipients = staff if internal else staff | {issue.created_by}
    notes.notify(
        db,
        recipients,
        actor_id=principal.id,
        issue=issue,
        title=f"New comment on {issue.issue_number}",
        message=data.content[:200],
    )
    await db.commit()
    return CommentOut(
        id=comment.id,
        content=comment.content,
        visibility=comment.visibility,
        author=PersonRef.model_validate(principal.user),
        created_at=comment.created_at,
    )
