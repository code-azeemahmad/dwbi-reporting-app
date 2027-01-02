"""Handing an issue to a maintenance officer, and the officer's progress (ADR-024)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import (
    DomainValidationError,
    InvalidTransitionError,
    PermissionDeniedError,
)
from app.core.permissions import Principal
from app.models import (
    Issue,
    IssueAssignment,
    IssueComment,
    IssueStatusHistory,
    User,
)
from app.models.enums import (
    DONE_STATUSES,
    CommentVisibility,
    IssueStatus,
    RoleName,
    TrackedField,
)
from app.schemas.issue import AssignmentCreate, AssignmentUpdate, IssueDetail
from app.schemas.maintenance import OfficerOut
from app.services import email_service as email
from app.services import notification_service as notes
from app.services.issue_access import IssueAccess, active_officers, load_issue_for
from app.services.issue_service import detail_after_change, tracked_change


async def list_officers(db: AsyncSession, principal: Principal) -> list[OfficerOut]:
    """Officers an issue can be sent to, with how many unfinished jobs each has."""
    if not principal.is_admin and not principal.departments_with(RoleName.CHAIRMAN):
        raise PermissionDeniedError("Only a chairman can choose a maintenance officer")
    open_jobs = (
        select(func.count())
        .select_from(IssueAssignment)
        .join(Issue, Issue.id == IssueAssignment.issue_id)
        .where(
            IssueAssignment.officer_id == User.id,
            IssueAssignment.ended_at.is_(None),
            Issue.status.not_in([s.value for s in DONE_STATUSES]),
        )
        .correlate(User)
        .scalar_subquery()
    )
    rows = await db.execute(active_officers().add_columns(open_jobs).order_by(User.full_name))
    return [
        OfficerOut(id=user.id, full_name=user.full_name, open_jobs=count)
        for user, count in rows.all()
    ]


def _check_can_assign(access: IssueAccess) -> None:
    if not access.is_chairman:
        raise PermissionDeniedError("Only the chairman can send an issue to maintenance")
    if not access.can_assign:
        raise InvalidTransitionError(
            "Only an approved issue can be sent to maintenance",
            details={"from": access.status.value, "to": IssueStatus.ASSIGNED.value},
        )


async def assign(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: AssignmentCreate,
) -> IssueDetail:
    """Send an approved issue to an officer, or move an open one to another officer."""
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    _check_can_assign(access)
    officer = await db.scalar(active_officers().where(User.id == data.officer_id))
    if officer is None:
        raise DomainValidationError("Maintenance officer not found or inactive")
    issue, previous = access.issue, access.assignment
    if previous is not None and previous.officer_id == officer.id:
        raise DomainValidationError("This officer already has the issue")

    now = datetime.now(UTC)
    assignment = IssueAssignment(
        issue_id=issue.id,
        officer_id=officer.id,
        assigned_by=principal.id,
        instructions=data.instructions or None,
        assigned_at=now,
    )
    if previous is None:
        db.add(
            IssueStatusHistory(
                issue_id=issue.id,
                changed_by=principal.id,
                old_status=issue.status,
                new_status=IssueStatus.ASSIGNED,
            )
        )
        issue.status = IssueStatus.ASSIGNED
        db.add(tracked_change(issue, principal, TrackedField.OFFICER, "", officer.full_name))
    else:
        await _replace(db, principal, issue, previous, officer, now)
        # The workers stay on site when only the officer changes.
        assignment.worker_count = previous.worker_count
        assignment.started_at = previous.started_at
    db.add(assignment)
    await _tell_about_assignment(db, principal, issue, officer, first=previous is None)
    await db.commit()
    return await detail_after_change(db, settings, principal, issue)


async def _replace(
    db: AsyncSession,
    principal: Principal,
    issue: Issue,
    previous: IssueAssignment,
    officer: User,
    now: datetime,
) -> None:
    former = await db.get(User, previous.officer_id)
    assert former is not None  # noqa: S101 - FK guarantees existence
    previous.ended_at = now
    db.add(
        tracked_change(issue, principal, TrackedField.OFFICER, former.full_name, officer.full_name)
    )
    notes.notify(
        db,
        [former.id],
        actor_id=principal.id,
        issue=issue,
        title=f"{issue.issue_number} is no longer yours",
        message="The chairman moved this issue to another maintenance officer.",
    )
    await db.flush()  # the old row must end before the new one starts (unique index)


async def _tell_about_assignment(
    db: AsyncSession, principal: Principal, issue: Issue, officer: User, *, first: bool
) -> None:
    title = f"{issue.issue_number} was sent to you"
    message = f"{principal.user.full_name} asks you to take care of: {issue.title}"
    notes.notify(db, [officer.id], actor_id=principal.id, issue=issue, title=title, message=message)
    await email.queue_email(
        db, [officer.id], actor_id=principal.id, issue=issue, subject=title, message=message
    )
    if first and issue.created_by != officer.id:
        notes.notify(
            db,
            [issue.created_by],
            actor_id=principal.id,
            issue=issue,
            title=f"{issue.issue_number} is now with maintenance",
            message=f"{officer.full_name} will take care of the repair.",
        )


async def update_progress(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: AssignmentUpdate,
) -> IssueDetail:
    """The officer changes the number of workers and can tell the chairman why."""
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    assignment = access.assignment
    if assignment is None or not access.can_update_workers:
        raise PermissionDeniedError("Only the officer can update workers, while work is running")
    issue, before = access.issue, assignment.worker_count
    if data.worker_count != before:
        db.add(tracked_change(issue, principal, TrackedField.WORKERS, before, data.worker_count))
        assignment.worker_count = data.worker_count
    elif not data.note:
        raise DomainValidationError("Change the number of workers or write a note")
    if data.note:
        db.add(
            IssueComment(
                issue_id=issue.id,
                user_id=principal.id,
                content=data.note,
                visibility=CommentVisibility.MAINTENANCE,
            )
        )
    notes.notify(
        db,
        await notes.department_chairmen(db, issue.department_id),
        actor_id=principal.id,
        issue=issue,
        title=f"Progress on {issue.issue_number}",
        message=f"Workers on the job: {data.worker_count}"
        + (f". {data.note[:200]}" if data.note else ""),
    )
    await db.commit()
    return await detail_after_change(db, settings, principal, issue)
