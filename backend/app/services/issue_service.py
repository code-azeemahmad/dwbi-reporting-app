"""Issue reporting, discovery and lifecycle."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.campus import start_of_day
from app.core.config import Settings
from app.core.errors import DomainValidationError, PermissionDeniedError
from app.core.permissions import REPORTER_ROLES, Principal
from app.models import (
    Building,
    Department,
    Floor,
    Issue,
    IssueAssignment,
    IssueCategory,
    IssueChange,
    IssueCounter,
    IssueImage,
    IssueStatusHistory,
    Room,
    User,
)
from app.models.enums import DONE_STATUSES, PRIORITY_RANK, IssuePriority, IssueStatus, TrackedField
from app.schemas.common import Page, PageParams
from app.schemas.issue import (
    AssignmentOut,
    CategoryRef,
    DepartmentRef,
    IssueChangeOut,
    IssueCreate,
    IssueDetail,
    IssueListItem,
    IssuePermissions,
    IssueRef,
    IssueUpdate,
    PersonRef,
    Ref,
    StatusChange,
    StatusHistoryOut,
)
from app.services import email_service as email
from app.services import notification_service as notes
from app.services import upload_service, workflow
from app.services.issue_access import (
    IssueAccess,
    access_to,
    load_issue_for,
    visible_issues_clause,
)
from app.services.organization_service import validate_location
from app.services.storage import ObjectStorage

CHANGE_TEXT_LENGTH = 100  # issue_changes.old_value and new_value
FINANCIAL_FIELDS = ("estimated_cost", "requested_budget", "justification")


def is_delayed(status: str, created_at: datetime, settings: Settings) -> bool:
    threshold = datetime.now(UTC) - timedelta(days=settings.delay_threshold_days)
    return status not in DONE_STATUSES and created_at < threshold


def delayed_clause(settings: Settings):
    threshold = datetime.now(UTC) - timedelta(days=settings.delay_threshold_days)
    return (Issue.status.not_in([s.value for s in DONE_STATUSES])) & (Issue.created_at < threshold)


# Creation ----------------------------------------------------------------------------


async def _next_issue_number(db: AsyncSession, department: Department) -> str:
    year = datetime.now(UTC).year
    stmt = (
        pg_insert(IssueCounter)
        .values(department_id=department.id, year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=[IssueCounter.department_id, IssueCounter.year],
            set_={"last_value": IssueCounter.last_value + 1},
        )
        .returning(IssueCounter.last_value)
    )
    value = await db.scalar(stmt)
    return f"{department.code}-{year}-{value:05d}"


async def _validate_new_issue(
    db: AsyncSession, principal: Principal, data: IssueCreate
) -> tuple[Department, IssueCategory]:
    department = await db.get(Department, data.department_id)
    if department is None or not department.is_active:
        raise DomainValidationError("Department not found or inactive")
    if not principal.has_role_in(department.id, *REPORTER_ROLES):
        raise PermissionDeniedError("You cannot report issues for this department")
    category = await db.get(IssueCategory, data.category_id)
    if category is None or not category.is_active:
        raise DomainValidationError("Category not found or inactive")
    if not category.is_financial and not (data.building_id and data.floor_id):
        raise DomainValidationError("Building and floor are required for this category")
    if not category.is_financial and any(getattr(data, f) is not None for f in FINANCIAL_FIELDS):
        raise DomainValidationError("Financial details are only allowed for financial categories")
    await validate_location(db, department.id, data.building_id, data.floor_id, data.room_id)
    return department, category


def _is_urgent(issue: Issue, category: IssueCategory) -> bool:
    return category.is_financial or issue.priority == IssuePriority.CRITICAL


async def _email_chairman_if_urgent(
    db: AsyncSession,
    principal: Principal,
    issue: Issue,
    category: IssueCategory,
    chairmen: set[uuid.UUID],
) -> None:
    """Financial and critical issues reach the chairman by email, not only in the app."""
    if not _is_urgent(issue, category):
        return
    await email.queue_email(
        db,
        chairmen,
        actor_id=principal.id,
        issue=issue,
        subject=f"Approval required: {issue.issue_number}",
        message="A financial or critical issue is awaiting your approval.",
    )


async def create_issue(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    principal: Principal,
    data: IssueCreate,
) -> IssueDetail:
    department, category = await _validate_new_issue(db, principal, data)
    issue = Issue(
        id=uuid.uuid4(),
        issue_number=await _next_issue_number(db, department),
        status=IssueStatus.SUBMITTED,
        created_by=principal.id,
        **data.model_dump(exclude={"upload_ids"}),
    )
    db.add(issue)
    await db.flush()
    db.add(
        IssueStatusHistory(
            issue_id=issue.id, changed_by=principal.id, old_status=None, new_status=issue.status
        )
    )
    # Uploads are verified inside this transaction: no issue exists with unverified images.
    await upload_service.attach_uploads(db, storage, principal, issue.id, data.upload_ids)
    chairmen = await notes.department_chairmen(db, department.id)
    notes.notify(
        db,
        chairmen,
        actor_id=principal.id,
        issue=issue,
        title=f"New issue {issue.issue_number}",
        message=f"{principal.user.full_name} reported: {issue.title}",
    )
    await _email_chairman_if_urgent(db, principal, issue, category, chairmen)
    await db.commit()
    return await get_issue_detail(db, settings, principal, issue.id)


# Listing -----------------------------------------------------------------------------


@dataclass(frozen=True)
class IssueFilters:
    status: list[IssueStatus] | None = None
    priority: list[IssuePriority] | None = None
    department_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    q: str | None = None
    reported_by_me: bool = False
    delayed: bool = False
    # Instead of one room. An empty list matches nothing.
    room_ids: list[uuid.UUID] | None = None
    # Days on campus, both included, by one of the issue's dates.
    from_day: date | None = None
    to_day: date | None = None
    dated_by: Literal["created_at", "resolved_at", "closed_at"] = "created_at"
    sort: str = "-created_at"


_PRIORITY_ORDER = case(
    {p.value: rank for p, rank in PRIORITY_RANK.items()}, value=Issue.priority, else_=0
)
SORTS = {
    "created_at": Issue.created_at.asc(),
    "-created_at": Issue.created_at.desc(),
    "updated_at": Issue.updated_at.asc(),
    "-updated_at": Issue.updated_at.desc(),
    "priority": _PRIORITY_ORDER.asc(),
    "-priority": _PRIORITY_ORDER.desc(),
    "status": Issue.status.asc(),
}


def _conditions(principal: Principal, f: IssueFilters, settings: Settings) -> list:
    conds = [visible_issues_clause(principal)]
    if f.status:
        conds.append(Issue.status.in_([s.value for s in f.status]))
    if f.priority:
        conds.append(Issue.priority.in_([p.value for p in f.priority]))
    for column, value in (
        (Issue.department_id, f.department_id),
        (Issue.building_id, f.building_id),
        (Issue.floor_id, f.floor_id),
        (Issue.room_id, f.room_id),
        (Issue.category_id, f.category_id),
    ):
        if value:
            conds.append(column == value)
    if f.q:
        like = f"%{f.q.strip()}%"
        conds.append(
            or_(
                Issue.title.ilike(like),
                Issue.description.ilike(like),
                Issue.issue_number.ilike(like),
            )
        )
    if f.reported_by_me:
        conds.append(Issue.created_by == principal.id)
    if f.delayed:
        conds.append(delayed_clause(settings))
    if f.room_ids is not None:
        conds.append(Issue.room_id.in_(f.room_ids))
    day = getattr(Issue, f.dated_by)
    if f.from_day:
        conds.append(day >= start_of_day(f.from_day))
    if f.to_day:
        conds.append(day < start_of_day(f.to_day + timedelta(days=1)))
    return conds


def list_select() -> Select:
    return (
        select(
            Issue,
            Department.code,
            IssueCategory.name,
            Building.name,
            Floor.name,
            Room.room_number,
            User.full_name,
        )
        .join(Department, Department.id == Issue.department_id)
        .join(IssueCategory, IssueCategory.id == Issue.category_id)
        .join(User, User.id == Issue.created_by)
        .outerjoin(Building, Building.id == Issue.building_id)
        .outerjoin(Floor, Floor.id == Issue.floor_id)
        .outerjoin(Room, Room.id == Issue.room_id)
    )


def room_label(room_number: str) -> str:
    """'N4' reads "Room N4"; a number that is already a name ('Lab 1') stands alone."""
    return room_number if " " in room_number else f"Room {room_number}"


def to_list_item(row, settings: Settings) -> IssueListItem:
    issue, dept_code, category, building, floor, room, reporter = row
    location = " · ".join(p for p in (building, floor, room and room_label(room)) if p)
    return IssueListItem(
        id=issue.id,
        issue_number=issue.issue_number,
        title=issue.title,
        status=issue.status,
        priority=issue.priority,
        department_code=dept_code,
        category_name=category,
        location=location or "Department-wide",
        reporter_name=reporter,
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        is_delayed=is_delayed(issue.status, issue.created_at, settings),
    )


async def list_issues(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    filters: IssueFilters,
    params: PageParams,
) -> Page[IssueListItem]:
    conds = _conditions(principal, filters, settings)
    total = await db.scalar(select(func.count(Issue.id)).where(*conds)) or 0
    order = SORTS.get(filters.sort, SORTS["-created_at"])
    rows = await db.execute(
        list_select()
        .where(*conds)
        .order_by(order, Issue.created_at.desc())
        .offset(params.offset)
        .limit(params.page_size)
    )
    return Page(
        items=[to_list_item(r, settings) for r in rows.all()],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


# Detail ------------------------------------------------------------------------------


def _permissions(access: IssueAccess) -> IssuePermissions:
    return IssuePermissions(
        allowed_transitions=workflow.allowed_targets(access.actor(), access.status),
        can_edit=access.can_edit_details,
        can_comment=access.can_comment,
        can_comment_internal=access.can_comment and access.is_chairman,
        can_comment_maintenance=access.can_comment_maintenance,
        can_add_images=access.can_add_images,
        can_remove_any_image=access.can_manage,
        can_add_documents=access.can_add_documents,
        can_set_priority=access.can_manage or access.can_edit_details,
        can_assign=access.can_assign,
        can_update_workers=access.can_update_workers,
    )


async def _assignment_out(db: AsyncSession, access: IssueAccess) -> AssignmentOut | None:
    assignment = access.assignment
    if assignment is None:
        return None
    return AssignmentOut(
        officer=PersonRef.model_validate(await db.get(User, assignment.officer_id)),
        officer_available=access.officer_available,
        instructions=assignment.instructions if access.sees_maintenance else None,
        worker_count=assignment.worker_count,
        assigned_at=assignment.assigned_at,
        started_at=assignment.started_at,
    )


async def _ref(db: AsyncSession, model, entity_id, label_attr: str) -> Ref | None:
    if entity_id is None:
        return None
    entity = await db.get(model, entity_id)
    return Ref(id=entity.id, name=getattr(entity, label_attr)) if entity else None


async def build_detail(db: AsyncSession, settings: Settings, access: IssueAccess) -> IssueDetail:
    issue = access.issue
    department = await db.get(Department, issue.department_id)
    reporter = await db.get(User, issue.created_by)
    duplicate = await db.get(Issue, issue.duplicate_of_id) if issue.duplicate_of_id else None
    image_count = await db.scalar(select(func.count()).where(IssueImage.issue_id == issue.id))
    files = await upload_service.count_files(db, issue.id)
    return IssueDetail(
        id=issue.id,
        issue_number=issue.issue_number,
        title=issue.title,
        description=issue.description,
        status=issue.status,
        priority=issue.priority,
        department=DepartmentRef(id=department.id, name=department.name, code=department.code),
        building=await _ref(db, Building, issue.building_id, "name"),
        floor=await _ref(db, Floor, issue.floor_id, "name"),
        room=await _ref(db, Room, issue.room_id, "room_number"),
        category=CategoryRef.model_validate(access.category),
        reporter=PersonRef.model_validate(reporter),
        estimated_cost=issue.estimated_cost,
        requested_budget=issue.requested_budget,
        justification=issue.justification,
        duplicate_of=IssueRef.model_validate(duplicate) if duplicate else None,
        assignment=await _assignment_out(db, access),
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        resolved_at=issue.resolved_at,
        closed_at=issue.closed_at,
        is_delayed=is_delayed(issue.status, issue.created_at, settings),
        image_count=image_count or 0,
        remaining_files=max(0, upload_service.MAX_FILES_PER_ISSUE - files),
        permissions=_permissions(access),
    )


async def get_issue_detail(
    db: AsyncSession, settings: Settings, principal: Principal, issue_id: uuid.UUID
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id)
    return await build_detail(db, settings, access)


async def detail_after_change(
    db: AsyncSession, settings: Settings, principal: Principal, issue: Issue
) -> IssueDetail:
    """The issue as it is after this user's own change, which may have ended their access."""
    await db.refresh(issue)
    return await build_detail(db, settings, await access_to(db, principal, issue))


# Updates -----------------------------------------------------------------------------


def _check_update_permissions(access: IssueAccess, data: IssueUpdate) -> None:
    fields = data.model_fields_set
    content_fields = {"title", "description", *FINANCIAL_FIELDS} & fields
    triage_fields = {"priority", "category_id"} & fields
    if content_fields and not access.can_edit_details:
        raise PermissionDeniedError("Only the reporter can edit details before review starts")
    if triage_fields and not (access.can_edit_details or access.can_manage):
        raise PermissionDeniedError("You cannot change the priority or category of this issue")


def tracked_change(
    issue: Issue, principal: Principal, field: TrackedField, old: object, new: object
) -> IssueChange:
    """A change next to the status in the history. The old value is empty the first time."""
    return IssueChange(
        issue_id=issue.id,
        changed_by=principal.id,
        field=field,
        old_value=str(old)[:CHANGE_TEXT_LENGTH],
        new_value=str(new)[:CHANGE_TEXT_LENGTH],
    )


def _record_changes(
    db: AsyncSession,
    principal: Principal,
    access: IssueAccess,
    changes: dict,
    category: IssueCategory,
) -> None:
    """Keep who changed the priority or category, and from what (before it is applied)."""
    issue = access.issue
    tracked = {
        TrackedField.PRIORITY: (issue.priority, changes.get("priority", issue.priority)),
        TrackedField.CATEGORY: (access.category.name, category.name),
    }
    db.add_all(
        tracked_change(issue, principal, field, old, new)
        for field, (old, new) in tracked.items()
        if old != new
    )


async def update_issue(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: IssueUpdate,
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    _check_update_permissions(access, data)
    issue = access.issue
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes:
        category = await db.get(IssueCategory, changes["category_id"])
        if category is None or not category.is_active:
            raise DomainValidationError("Category not found or inactive")
    else:
        category = access.category
    financial_after = {f: changes.get(f, getattr(issue, f)) for f in FINANCIAL_FIELDS}
    if not category.is_financial and any(v is not None for v in financial_after.values()):
        raise DomainValidationError("Financial details are only allowed for financial categories")
    was_urgent = _is_urgent(issue, access.category)
    _record_changes(db, principal, access, changes, category)
    for field, value in changes.items():
        setattr(issue, field, value)
    if not was_urgent and _is_urgent(issue, category):
        chairmen = await notes.department_chairmen(db, issue.department_id)
        notes.notify(
            db,
            chairmen,
            actor_id=principal.id,
            issue=issue,
            title=f"{issue.issue_number} is now urgent",
            message=f"This issue is now financial or critical: {issue.title}",
        )
        await _email_chairman_if_urgent(db, principal, issue, category, chairmen)
    await db.commit()
    return await get_issue_detail(db, settings, principal, issue_id)


async def _validate_duplicate_target(
    db: AsyncSession, access: IssueAccess, duplicate_of_id: uuid.UUID
) -> None:
    original = await db.get(Issue, duplicate_of_id)
    if (
        original is None
        or original.id == access.issue.id
        or original.department_id != access.issue.department_id
    ):
        raise DomainValidationError("The original issue must be another issue in this department")


def _check_worker_count(access: IssueAccess, data: StatusChange) -> None:
    officer_starts = access.is_officer and data.status == IssueStatus.IN_PROGRESS
    if officer_starts and data.worker_count is None:
        raise DomainValidationError("Enter how many workers you are sending")
    if data.worker_count is not None and not officer_starts:
        raise DomainValidationError("worker_count is only valid when an officer starts work")


def _move_assignment(
    assignment: IssueAssignment, data: StatusChange, old_status: str, now: datetime
) -> None:
    """Keep the officer's assignment in step with the new status."""
    source = IssueStatus(old_status)
    if workflow.is_give_back(source, data.status) or workflow.is_reopen(source, data.status):
        assignment.ended_at = now
    elif data.status == IssueStatus.IN_PROGRESS:
        assignment.worker_count = data.worker_count
        assignment.started_at = now


async def change_status(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: StatusChange,
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    if data.status == IssueStatus.ASSIGNED:
        raise DomainValidationError("Choose the maintenance officer to send the issue to")
    workflow.check_transition(access.actor(), access.status, data.status, data.reason)
    _check_worker_count(access, data)
    issue = access.issue
    if data.duplicate_of_id is not None:
        if data.status != IssueStatus.DUPLICATE:
            raise DomainValidationError("duplicate_of_id is only valid when marking a duplicate")
        await _validate_duplicate_target(db, access, data.duplicate_of_id)
        issue.duplicate_of_id = data.duplicate_of_id

    old_status = issue.status
    reopened = workflow.is_reopen(IssueStatus(old_status), data.status)
    now = datetime.now(UTC)
    issue.status = data.status
    if reopened:
        # Back to review: the issue is approved again from scratch.
        issue.resolved_at = None
        issue.closed_at = None
    elif data.status == IssueStatus.RESOLVED:
        issue.resolved_at = now
    elif data.status == IssueStatus.CLOSED:
        issue.closed_at = now
    if access.assignment is not None:
        _move_assignment(access.assignment, data, old_status, now)
        if data.worker_count is not None:
            db.add(tracked_change(issue, principal, TrackedField.WORKERS, "", data.worker_count))
    db.add(
        IssueStatusHistory(
            issue_id=issue.id,
            changed_by=principal.id,
            old_status=old_status,
            new_status=data.status,
            reason=data.reason or None,
        )
    )
    await _notify_status_change(db, principal, access, data, reopened=reopened)
    await db.commit()
    return await detail_after_change(db, settings, principal, issue)


async def _notify_status_change(
    db: AsyncSession,
    principal: Principal,
    access: IssueAccess,
    data: StatusChange,
    *,
    reopened: bool = False,
) -> None:
    issue = access.issue
    label = data.status.value.replace("_", " ")
    message = f"Status changed to {label}"
    if data.reason:
        message += f": {data.reason}"
    chairmen = await notes.department_chairmen(db, issue.department_id)
    recipients: set[uuid.UUID | None] = {issue.created_by} | (chairmen if reopened else set())
    if access.assignment is not None:
        recipients |= chairmen  # the chairman and the officer follow each other's steps
    officer = access.officer_to_tell
    if not reopened:
        recipients.add(officer)
    title = (
        f"{issue.issue_number} was reopened" if reopened else f"{issue.issue_number} is now {label}"
    )
    notes.notify(
        db,
        recipients,
        actor_id=principal.id,
        issue=issue,
        title=title,
        message=message,
    )
    await email.queue_email(
        db, [issue.created_by], actor_id=principal.id, issue=issue, subject=title, message=message
    )
    if reopened:
        # Reopening ended the officer's access, so the reason is not for them.
        notes.notify(
            db,
            {officer} - recipients,
            actor_id=principal.id,
            issue=issue,
            title=title,
            message="It is back with the chairman for review.",
        )
        await _email_chairman_if_urgent(db, principal, issue, access.category, chairmen)


async def list_history(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID
) -> list[StatusHistoryOut]:
    await load_issue_for(db, principal, issue_id)
    rows = await db.execute(
        select(IssueStatusHistory, User)
        .join(User, User.id == IssueStatusHistory.changed_by)
        .where(IssueStatusHistory.issue_id == issue_id)
        .order_by(IssueStatusHistory.created_at.asc(), IssueStatusHistory.id)
    )
    return [
        StatusHistoryOut(
            id=h.id,
            old_status=h.old_status,
            new_status=h.new_status,
            reason=h.reason,
            changed_by=PersonRef.model_validate(u),
            created_at=h.created_at,
        )
        for h, u in rows.all()
    ]


async def list_changes(
    db: AsyncSession, principal: Principal, issue_id: uuid.UUID
) -> list[IssueChangeOut]:
    await load_issue_for(db, principal, issue_id)
    rows = await db.execute(
        select(IssueChange, User)
        .join(User, User.id == IssueChange.changed_by)
        .where(IssueChange.issue_id == issue_id)
        .order_by(IssueChange.created_at.asc(), IssueChange.id)
    )
    return [
        IssueChangeOut(
            id=change.id,
            field=change.field,
            old_value=change.old_value,
            new_value=change.new_value,
            changed_by=PersonRef.model_validate(user),
            created_at=change.created_at,
        )
        for change, user in rows.all()
    ]
