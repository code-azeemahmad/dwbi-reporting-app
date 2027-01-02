"""Role dashboards. Every aggregate is computed over the caller's authorised scope only."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import PermissionDeniedError
from app.core.permissions import Principal
from app.models import (
    Building,
    Department,
    Floor,
    Issue,
    IssueAssignment,
    IssueCategory,
    Room,
    User,
    UserRole,
)
from app.models.enums import DONE_STATUSES, IssuePriority, IssueStatus, RoleName
from app.models.user import CHAIRMAN_ROLE_ID
from app.schemas.dashboard import (
    AdminDashboard,
    ChairmanDashboard,
    CountItem,
    MaintenanceDashboard,
    ManagementDashboard,
    TeacherDashboard,
    TrendPoint,
)
from app.schemas.issue import IssueListItem
from app.services.issue_access import assigned_to
from app.services.issue_service import delayed_clause, list_select, to_list_item

S = IssueStatus
RECENT_LIMIT = 8
TREND_MONTHS = 6
TOP_ROOMS = 10
OPEN_STATUSES = [s.value for s in S if s not in DONE_STATUSES]


def _label(value: str) -> str:
    return value.replace("_", " ").title()


async def _status_counts(db: AsyncSession, *conds: ColumnElement[bool]) -> dict[str, int]:
    rows = await db.execute(select(Issue.status, func.count()).where(*conds).group_by(Issue.status))
    return {status: count for status, count in rows.all()}


def _sum(counts: dict[str, int], *statuses: IssueStatus) -> int:
    return sum(counts.get(s.value, 0) for s in statuses)


async def _issues(
    db: AsyncSession, settings: Settings, *conds, order=None, limit: int = RECENT_LIMIT
) -> list[IssueListItem]:
    rows = await db.execute(
        list_select()
        .where(*conds)
        .order_by(order if order is not None else Issue.created_at.desc())
        .limit(limit)
    )
    return [to_list_item(r, settings) for r in rows.all()]


def _scope(principal: Principal, allowed: frozenset[uuid.UUID], requested: uuid.UUID | None):
    if not allowed:
        raise PermissionDeniedError("This dashboard is not available for your role")
    if requested is not None:
        if requested not in allowed:
            raise PermissionDeniedError("Not permitted for this department")
        return Issue.department_id == requested
    return Issue.department_id.in_(allowed)


async def teacher_dashboard(
    db: AsyncSession, settings: Settings, principal: Principal
) -> TeacherDashboard:
    mine = Issue.created_by == principal.id
    counts = await _status_counts(db, mine)
    return TeacherDashboard(
        total=sum(counts.values()),
        pending=_sum(counts, S.SUBMITTED, S.UNDER_REVIEW, S.APPROVED, S.ASSIGNED),
        in_progress=_sum(counts, S.IN_PROGRESS),
        resolved=_sum(counts, S.RESOLVED, S.CLOSED),
        closed_without_action=_sum(counts, S.REJECTED, S.DUPLICATE),
        recent=await _issues(db, settings, mine),
    )


async def management_dashboard(
    db: AsyncSession, settings: Settings, principal: Principal, department_id: uuid.UUID | None
) -> ManagementDashboard:
    scope = _scope(principal, principal.departments_with(RoleName.CHAIRMAN), department_id)
    counts = await _status_counts(db, scope)
    critical_open = await db.scalar(
        select(func.count()).where(
            scope, Issue.priority == IssuePriority.CRITICAL, Issue.status.in_(OPEN_STATUSES)
        )
    )
    delayed = await db.scalar(select(func.count()).where(scope, delayed_clause(settings)))
    return ManagementDashboard(
        total=sum(counts.values()),
        new=_sum(counts, S.SUBMITTED),
        under_review=_sum(counts, S.UNDER_REVIEW),
        approved=_sum(counts, S.APPROVED),
        assigned=_sum(counts, S.ASSIGNED),
        in_progress=_sum(counts, S.IN_PROGRESS),
        critical_open=critical_open or 0,
        delayed=delayed or 0,
        recent=await _issues(db, settings, scope),
    )


async def maintenance_dashboard(
    db: AsyncSession, settings: Settings, principal: Principal
) -> MaintenanceDashboard:
    if not principal.is_maintenance_officer:
        raise PermissionDeniedError("This dashboard is not available for your role")
    mine = assigned_to(principal.id)
    counts = await _status_counts(db, mine)
    workers = await db.scalar(
        select(func.sum(IssueAssignment.worker_count))
        .join(Issue, Issue.id == IssueAssignment.issue_id)
        .where(
            IssueAssignment.officer_id == principal.id,
            IssueAssignment.ended_at.is_(None),
            Issue.status == S.IN_PROGRESS,
        )
    )
    delayed = await db.scalar(select(func.count()).where(mine, delayed_clause(settings)))
    return MaintenanceDashboard(
        new=_sum(counts, S.ASSIGNED),
        in_progress=_sum(counts, S.IN_PROGRESS),
        delayed=delayed or 0,
        finished=_sum(counts, S.RESOLVED, S.CLOSED),
        workers=workers or 0,
        jobs=await _issues(
            db,
            settings,
            mine,
            Issue.status.in_([S.ASSIGNED, S.IN_PROGRESS]),
            order=Issue.created_at.asc(),
        ),
    )


async def _grouped(db: AsyncSession, label_col, join_model, join_on, scope) -> list[CountItem]:
    rows = await db.execute(
        select(join_model.id, label_col, func.count(Issue.id))
        .join(join_model, join_on)
        .where(scope)
        .group_by(join_model.id, label_col)
        .order_by(func.count(Issue.id).desc())
    )
    return [CountItem(key=str(k), label=label, count=c) for k, label, c in rows.all()]


async def _room_counts(db: AsyncSession, scope) -> list[CountItem]:
    label = Building.name + " · " + Room.room_number
    rows = await db.execute(
        select(Room.id, label, func.count(Issue.id))
        .join(Room, Room.id == Issue.room_id)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Building, Building.id == Floor.building_id)
        .where(scope)
        .group_by(Room.id, label)
        .order_by(func.count(Issue.id).desc())
        .limit(TOP_ROOMS)
    )
    return [CountItem(key=str(k), label=lbl, count=c) for k, lbl, c in rows.all()]


def trend_month_starts(now: datetime, count: int) -> list[datetime]:
    """First instant of each of the last `count` calendar months, ending with the current one."""
    starts = []
    for back in range(count - 1, -1, -1):
        year, month_index = divmod(now.year * 12 + now.month - 1 - back, 12)
        starts.append(datetime(year, month_index + 1, 1, tzinfo=UTC))
    return starts


async def _trend(db: AsyncSession, scope) -> list[TrendPoint]:
    starts = trend_month_starts(datetime.now(UTC), TREND_MONTHS)
    start = starts[0]
    months = [s.strftime("%Y-%m") for s in starts]

    async def by_month(column) -> dict[str, int]:
        month = func.to_char(func.date_trunc("month", column), "YYYY-MM")
        rows = await db.execute(
            select(month, func.count()).where(scope, column >= start).group_by(month)
        )
        return {m: c for m, c in rows.all()}

    reported = await by_month(Issue.created_at)
    resolved = await by_month(Issue.resolved_at)
    return [
        TrendPoint(month=m, reported=reported.get(m, 0), resolved=resolved.get(m, 0))
        for m in months
    ]


async def chairman_dashboard(
    db: AsyncSession, settings: Settings, principal: Principal, department_id: uuid.UUID | None
) -> ChairmanDashboard:
    scope = _scope(principal, principal.departments_with(RoleName.CHAIRMAN), department_id)
    counts = await _status_counts(db, scope)
    open_scope = Issue.status.in_(OPEN_STATUSES)
    priority_rows = await db.execute(
        select(Issue.priority, func.count()).where(scope).group_by(Issue.priority)
    )
    priorities = {p: c for p, c in priority_rows.all()}
    avg_seconds = await db.scalar(
        select(func.avg(extract("epoch", Issue.resolved_at - Issue.created_at))).where(
            scope, Issue.resolved_at.is_not(None)
        )
    )
    delayed = delayed_clause(settings)
    return ChairmanDashboard(
        total=sum(counts.values()),
        open=sum(counts.get(s, 0) for s in OPEN_STATUSES),
        resolved=_sum(counts, S.RESOLVED, S.CLOSED),
        delayed_count=await db.scalar(select(func.count()).where(scope, delayed)) or 0,
        average_resolution_days=round(float(avg_seconds) / 86400, 1) if avg_seconds else None,
        by_status=[
            CountItem(key=s.value, label=_label(s.value), count=counts.get(s.value, 0)) for s in S
        ],
        by_priority=[
            CountItem(key=p.value, label=_label(p.value), count=priorities.get(p.value, 0))
            for p in IssuePriority
        ],
        by_category=await _grouped(
            db, IssueCategory.name, IssueCategory, IssueCategory.id == Issue.category_id, scope
        ),
        by_room=await _room_counts(db, scope),
        trend=await _trend(db, scope),
        critical_unresolved=await _issues(
            db, settings, scope, open_scope, Issue.priority == IssuePriority.CRITICAL
        ),
        delayed=await _issues(db, settings, scope, delayed, order=Issue.created_at.asc()),
        recent=await _issues(db, settings, scope),
    )


async def admin_dashboard(db: AsyncSession, principal: Principal) -> AdminDashboard:
    if not principal.is_admin:
        raise PermissionDeniedError("System administrator role required")

    async def count(model, *conds) -> int:
        return await db.scalar(select(func.count()).select_from(model).where(*conds)) or 0

    chaired = (
        select(UserRole.department_id)
        .join(User, User.id == UserRole.user_id)
        .where(UserRole.role_id == CHAIRMAN_ROLE_ID, User.is_active.is_(True))
    )
    return AdminDashboard(
        users=await count(User),
        active_users=await count(User, User.is_active.is_(True)),
        departments=await count(Department),
        departments_without_chairman=await count(
            Department, Department.is_active.is_(True), Department.id.not_in(chaired)
        ),
        buildings=await count(Building),
        floors=await count(Floor),
        rooms=await count(Room),
        categories=await count(IssueCategory),
        issues=await count(Issue),
    )
