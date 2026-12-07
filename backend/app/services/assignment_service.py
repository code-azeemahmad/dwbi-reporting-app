"""Assigning issues to maintenance staff. Every (re)assignment adds a history row."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    DomainValidationError,
    InvalidTransitionError,
    PermissionDeniedError,
)
from app.core.permissions import Principal
from app.models import IssueAssignment, IssueStatusHistory, User
from app.models.enums import IssueStatus, RoleName
from app.schemas.issue import AssignmentCreate, AssignmentOut, IssueDetail, PersonRef
from app.services import email_service as email
from app.services import issue_service
from app.services import notification_service as notes
from app.services.issue_access import current_assignment, load_issue_for


def _instructions(notes_text: str | None) -> str:
    return f"\n\nInstructions: {notes_text.strip()}" if notes_text and notes_text.strip() else ""


async def assign_issue(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: AssignmentCreate,
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    if not access.is_manager:
        raise PermissionDeniedError("Only the convenience officer or chairman can assign issues")
    if not access.can_assign:
        raise InvalidTransitionError(f"An issue that is {access.status.value} cannot be assigned")
    issue = access.issue
    staff = await notes.department_users_with(db, issue.department_id, RoleName.MAINTENANCE_STAFF)
    if data.assigned_to not in staff:
        raise DomainValidationError("Assignee must be active maintenance staff of this department")

    now = datetime.now(UTC)
    previous = await current_assignment(db, issue.id)
    if previous is not None:
        if previous.assigned_to == data.assigned_to:
            raise ConflictError("The issue is already assigned to this person")
        previous.unassigned_at = now
    db.add(
        IssueAssignment(
            issue_id=issue.id,
            assigned_to=data.assigned_to,
            assigned_by=principal.id,
            notes=data.notes,
            assigned_at=now,
        )
    )
    if issue.status == IssueStatus.APPROVED:
        db.add(
            IssueStatusHistory(
                issue_id=issue.id,
                changed_by=principal.id,
                old_status=issue.status,
                new_status=IssueStatus.ASSIGNED,
            )
        )
        issue.status = IssueStatus.ASSIGNED
    notes.notify(
        db,
        [data.assigned_to],
        actor_id=principal.id,
        issue=issue,
        title=f"Assigned to you: {issue.issue_number}",
        message=issue.title,
    )
    await email.queue_email(
        db,
        [data.assigned_to],
        actor_id=principal.id,
        issue=issue,
        subject=f"Assigned to you: {issue.issue_number}",
        message=f"You have been assigned this issue.{_instructions(data.notes)}",
    )
    notes.notify(
        db,
        [issue.created_by],
        actor_id=principal.id,
        issue=issue,
        title=f"{issue.issue_number} has been assigned",
        message="Maintenance staff have been assigned to your issue",
    )
    await db.commit()
    return await issue_service.get_issue_detail(db, settings, principal, issue_id)


async def list_assignments(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID
) -> list[AssignmentOut]:
    access = await load_issue_for(db, principal, issue_id)
    if not access.sees_internal:
        raise PermissionDeniedError("Assignment history is visible to staff only")
    assignee = aliased(User)
    assigner = aliased(User)
    rows = await db.execute(
        select(IssueAssignment, assignee, assigner)
        .join(assignee, assignee.id == IssueAssignment.assigned_to)
        .join(assigner, assigner.id == IssueAssignment.assigned_by)
        .where(IssueAssignment.issue_id == issue_id)
        .order_by(IssueAssignment.assigned_at.asc())
    )
    return [
        AssignmentOut(
            id=a.id,
            assignee=PersonRef.model_validate(to),
            assigned_by=PersonRef.model_validate(by),
            notes=a.notes,
            assigned_at=a.assigned_at,
            completed_at=a.completed_at,
            unassigned_at=a.unassigned_at,
        )
        for a, to, by in rows.all()
    ]
