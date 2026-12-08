"""Issue reporting, discovery and lifecycle."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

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
    IssueCounter,
    IssueImage,
    IssueStatusHistory,
    Room,
    User,
)
from app.models.enums import DONE_STATUSES, PRIORITY_RANK, IssuePriority, IssueStatus, RoleName
from app.schemas.common import Page, PageParams
from app.schemas.issue import (
    CategoryRef,
    DepartmentRef,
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
    current_assignment,
    load_issue_for,
    visible_issues_clause,
)
from app.services.organization_service import validate_location
from app.services.storage import ObjectStorage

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


async def create_issue(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    principal: Principal,
    data: IssueCreate,
) -> IssueDetail:
    department, _ = await _validate_new_issue(db, principal, data)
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
    await upload_service.attach_uploads(
        db, storage, principal, issue.id, data.upload_ids, settings.upload_max_images_per_issue
    )
    notes.notify(
        db,
        await notes.department_managers(db, department.id),
        actor_id=principal.id,
        issue=issue,
        title=f"New issue {issue.issue_number}",
        message=f"{principal.user.full_name} reported: {issue.title}",
    )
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
    assigned_to_me: bool = False
    delayed: bool = False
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
    if f.assigned_to_me:
        conds.append(
            Issue.id.in_(
                select(IssueAssignment.issue_id).where(
                    IssueAssignment.assigned_to == principal.id,
                    IssueAssignment.unassigned_at.is_(None),
                )
            )
        )
    if f.delayed:
        conds.append(delayed_clause(settings))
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


def to_list_item(row, settings: Settings) -> IssueListItem:
    issue, dept_code, category, building, floor, room, reporter = row
    location = " · ".join(p for p in (building, floor, room and f"Room {room}") if p)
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
        allowed_transitions=workflow.allowed_targets(access.actor(), access.workflow_issue()),
        can_edit=access.can_edit_details,
        can_assign=access.can_assign,
        can_comment=access.can_comment,
        can_comment_internal=access.can_comment
        and (access.is_manager or access.is_current_assignee),
        can_comment_reporter_visible=access.can_comment
        and (access.is_manager or access.is_reporter),
        can_add_images=access.can_add_images,
        can_remove_any_image=access.can_manage,
        can_add_documents=access.can_add_documents,
        can_set_priority=access.can_manage or access.can_edit_details,
        awaiting_chairman_approval=workflow.awaits_chairman_approval(
            access.actor(), access.workflow_issue()
        ),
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
    assignment = await current_assignment(db, issue.id)
    assignee = await db.get(User, assignment.assigned_to) if assignment else None
    duplicate = await db.get(Issue, issue.duplicate_of_id) if issue.duplicate_of_id else None
    image_count = await db.scalar(select(func.count()).where(IssueImage.issue_id == issue.id))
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
        current_assignee=PersonRef.model_validate(assignee) if assignee else None,
        estimated_cost=issue.estimated_cost,
        requested_budget=issue.requested_budget,
        justification=issue.justification,
        duplicate_of=IssueRef.model_validate(duplicate) if duplicate else None,
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        resolved_at=issue.resolved_at,
        closed_at=issue.closed_at,
        is_delayed=is_delayed(issue.status, issue.created_at, settings),
        image_count=image_count or 0,
        permissions=_permissions(access),
    )


async def get_issue_detail(
    db: AsyncSession, settings: Settings, principal: Principal, issue_id: uuid.UUID
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id)
    return await build_detail(db, settings, access)


# Updates -----------------------------------------------------------------------------


def _check_update_permissions(access: IssueAccess, data: IssueUpdate) -> None:
    fields = data.model_fields_set
    content_fields = {"title", "description", *FINANCIAL_FIELDS} & fields
    triage_fields = {"priority", "category_id"} & fields
    if content_fields and not access.can_edit_details:
        raise PermissionDeniedError("Only the reporter can edit details before review starts")
    if triage_fields and not (access.can_edit_details or access.can_manage):
        raise PermissionDeniedError("You cannot change the priority or category of this issue")


def _guard_chairman_requirement(
    access: IssueAccess, category: IssueCategory, changes: dict
) -> None:
    """Only the chairman may lower priority or recategorize an issue out of chairman approval.

    Otherwise an officer could downgrade a critical/financial issue and approve it alone,
    bypassing ADR-P004.
    """
    if access.is_chairman or not access.is_manager:
        return
    required_before = access.workflow_issue().requires_chairman_approval
    priority_after = changes.get("priority", access.issue.priority)
    required_after = category.is_financial or priority_after == IssuePriority.CRITICAL
    if required_before and not required_after:
        raise PermissionDeniedError(
            "Only the chairman can lower the priority or change the category of an issue "
            "that requires chairman approval",
            code="chairman_approval_required",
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
    _guard_chairman_requirement(access, category, changes)
    financial_after = {f: changes.get(f, getattr(issue, f)) for f in FINANCIAL_FIELDS}
    if not category.is_financial and any(v is not None for v in financial_after.values()):
        raise DomainValidationError("Financial details are only allowed for financial categories")
    for field, value in changes.items():
        setattr(issue, field, value)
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


def _status_recipients(
    access: IssueAccess, target: IssueStatus, managers: set, reopened: bool
) -> set:
    recipients = {access.issue.created_by}
    if target == IssueStatus.RESOLVED or reopened:
        recipients |= managers
    return recipients


async def change_status(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    data: StatusChange,
) -> IssueDetail:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    workflow.check_transition(access.actor(), access.workflow_issue(), data.status, data.reason)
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
    assignment = await current_assignment(db, issue.id)
    if reopened:
        # Back to review: the issue is re-approved and reassigned from scratch.
        issue.resolved_at = None
        issue.closed_at = None
        if assignment is not None:
            assignment.unassigned_at = now
    elif data.status == IssueStatus.RESOLVED:
        issue.resolved_at = now
        if assignment is not None:
            assignment.completed_at = now
    elif data.status == IssueStatus.CLOSED:
        issue.closed_at = now
    db.add(
        IssueStatusHistory(
            issue_id=issue.id,
            changed_by=principal.id,
            old_status=old_status,
            new_status=data.status,
            reason=data.reason or None,
        )
    )
    await _notify_status_change(db, principal, access, data, assignment, reopened=reopened)
    await db.commit()
    return await get_issue_detail(db, settings, principal, issue_id)


async def _notify_status_change(
    db: AsyncSession,
    principal: Principal,
    access: IssueAccess,
    data: StatusChange,
    assignment: IssueAssignment | None,
    *,
    reopened: bool = False,
) -> None:
    issue = access.issue
    label = data.status.value.replace("_", " ")
    message = f"Status changed to {label}"
    if data.reason:
        message += f": {data.reason}"
    managers = await notes.department_managers(db, issue.department_id)
    recipients = _status_recipients(access, data.status, managers, reopened)
    if assignment is not None:
        recipients.add(assignment.assigned_to)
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
    awaiting_chairman = (
        data.status == IssueStatus.UNDER_REVIEW
        and access.workflow_issue().requires_chairman_approval
    )
    if awaiting_chairman:
        chairmen = await notes.department_users_with(db, issue.department_id, RoleName.CHAIRMAN)
        notes.notify(
            db,
            chairmen,
            actor_id=principal.id,
            issue=issue,
            title=f"Approval required: {issue.issue_number}",
            message="A financial or critical issue is awaiting chairman approval",
        )
        await email.queue_email(
            db,
            chairmen,
            actor_id=principal.id,
            issue=issue,
            subject=f"Approval required: {issue.issue_number}",
            message="A financial or critical issue is awaiting your approval.",
        )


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
