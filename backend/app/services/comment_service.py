"""Issue comments: for everyone on the issue, for maintenance, or the chairman's own notes."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import PermissionDeniedError
from app.core.permissions import Principal
from app.models import IssueComment, User
from app.models.enums import CommentVisibility
from app.schemas.issue import CommentCreate, CommentOut, PersonRef
from app.services import notification_service as notes
from app.services.issue_access import load_issue_for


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
    if access.hidden_comments:
        stmt = stmt.where(IssueComment.visibility.not_in(access.hidden_comments))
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
    if data.visibility == CommentVisibility.INTERNAL and not access.is_chairman:
        raise PermissionDeniedError("Only the chairman can add private notes")
    if data.visibility == CommentVisibility.MAINTENANCE and not access.can_comment_maintenance:
        raise PermissionDeniedError("Only the chairman and the maintenance officer can use this")

    comment = IssueComment(
        issue_id=issue_id, user_id=principal.id, content=data.content, visibility=data.visibility
    )
    db.add(comment)
    issue = access.issue
    chairmen = await notes.department_chairmen(db, issue.department_id)
    # Nobody hears about a comment they cannot read.
    recipients: set[uuid.UUID | None] = set(chairmen)
    if data.visibility == CommentVisibility.REPORTER_VISIBLE:
        recipients.add(issue.created_by)
    if data.visibility != CommentVisibility.INTERNAL:
        recipients.add(access.officer_to_tell)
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
