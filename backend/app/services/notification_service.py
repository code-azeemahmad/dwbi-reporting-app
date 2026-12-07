"""In-app notifications (ADR-P005: written in the caller's transaction; caller commits)."""

import uuid
from collections.abc import Iterable

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models import Issue, Notification, Role, User, UserRole
from app.models.enums import RoleName
from app.schemas.common import Page, PageParams
from app.schemas.notification import NotificationOut


async def department_users_with(
    db: AsyncSession, department_id: uuid.UUID, *roles: RoleName
) -> set[uuid.UUID]:
    rows = await db.scalars(
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .join(User, User.id == UserRole.user_id)
        .where(
            UserRole.department_id == department_id,
            Role.name.in_([r.value for r in roles]),
            User.is_active.is_(True),
        )
    )
    return set(rows.all())


async def department_managers(db: AsyncSession, department_id: uuid.UUID) -> set[uuid.UUID]:
    return await department_users_with(
        db, department_id, RoleName.CONVENIENCE_OFFICER, RoleName.CHAIRMAN
    )


def notify(
    db: AsyncSession,
    recipients: Iterable[uuid.UUID | None],
    *,
    actor_id: uuid.UUID,
    issue: Issue,
    title: str,
    message: str,
) -> None:
    """Queue one notification per distinct recipient, never notifying the actor."""
    for recipient in {r for r in recipients if r is not None and r != actor_id}:
        db.add(
            Notification(recipient_id=recipient, issue_id=issue.id, title=title, message=message)
        )


async def list_notifications(
    db: AsyncSession, user_id: uuid.UUID, params: PageParams, unread_only: bool
) -> Page[NotificationOut]:
    stmt = select(Notification).where(Notification.recipient_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await db.execute(
        stmt.add_columns(Issue.issue_number)
        .outerjoin(Issue, Issue.id == Notification.issue_id)
        .order_by(Notification.created_at.desc())
        .offset(params.offset)
        .limit(params.page_size)
    )
    items = [
        NotificationOut(
            id=n.id,
            issue_id=n.issue_id,
            issue_number=number,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n, number in rows.all()
    ]
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


async def unread_count(db: AsyncSession, user_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count()).where(
                Notification.recipient_id == user_id, Notification.is_read.is_(False)
            )
        )
        or 0
    )


async def mark_read(db: AsyncSession, user_id: uuid.UUID, notification_id: uuid.UUID) -> None:
    result = await db.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.recipient_id == user_id)
        .values(is_read=True)
    )
    if result.rowcount == 0:
        raise NotFoundError("Notification not found")
    await db.commit()


async def mark_all_read(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(Notification)
        .where(Notification.recipient_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await db.commit()
