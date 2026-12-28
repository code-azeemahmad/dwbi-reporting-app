"""Writes the sample issues to the database, and removes them again."""

import logging
import secrets
import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import batched

from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import (
    Building,
    Department,
    Floor,
    Issue,
    IssueCategory,
    IssueChange,
    IssueComment,
    IssueCounter,
    IssueDocument,
    IssueImage,
    IssueStatusHistory,
    Role,
    Room,
    Upload,
    User,
    UserRole,
)
from app.models.enums import RoleName
from app.models.user import CHAIRMAN_ROLE_ID
from app.seed.sample.generator import (
    DEFAULT_COUNT,
    SampleCategory,
    SampleDepartment,
    SampleIssue,
    SampleRoom,
    generate,
)
from app.services.storage import ObjectStorage

logger = logging.getLogger(__name__)

# `.invalid` is reserved and can never receive mail (RFC 2606).
SAMPLE_EMAIL_DOMAIN = "sample.invalid"
IS_SAMPLE_USER = User.email.like(f"%@{SAMPLE_EMAIL_DOMAIN}")
TEACHERS_PER_DEPARTMENT = 4
BATCH_ROWS = 1000


class SampleDataError(Exception):
    """The sample data cannot be loaded or removed; the message says why."""


@dataclass(frozen=True)
class PurgeResult:
    issues: int
    users: int


def sample_user_ids():
    return select(User.id).where(IS_SAMPLE_USER)


def _sample_issue_ids():
    return select(Issue.id).where(Issue.created_by.in_(sample_user_ids()))


async def _create_teachers(
    db: AsyncSession, departments: Iterable[Department], now: datetime
) -> dict[uuid.UUID, tuple[uuid.UUID, ...]]:
    """Deactivated accounts with a password nobody knows: reporters that cannot sign in."""
    password = hash_password(secrets.token_urlsafe(32))
    role_id = await db.scalar(select(Role.id).where(Role.name == RoleName.TEACHER))
    users, grants, by_department = [], [], {}
    for department in departments:
        ids = tuple(uuid.uuid4() for _ in range(TEACHERS_PER_DEPARTMENT))
        by_department[department.id] = ids
        for n, user_id in enumerate(ids, start=1):
            users.append(
                {
                    "id": user_id,
                    "full_name": f"Sample Teacher {department.code} {n}",
                    "email": f"teacher{n}.{department.code.lower()}@{SAMPLE_EMAIL_DOMAIN}",
                    "hashed_password": password,
                    "is_active": False,
                    # Later status changes on their issues were made by people (_real_work).
                    "created_at": now,
                }
            )
            grants.append({"user_id": user_id, "role_id": role_id, "department_id": department.id})
    await db.execute(insert(User), users)
    await db.execute(insert(UserRole), grants)
    return by_department


async def _load_departments(db: AsyncSession, now: datetime) -> list[SampleDepartment]:
    """Active departments with a chairman and at least one active room."""
    chairman_rows = await db.execute(
        select(UserRole.department_id, UserRole.user_id).where(UserRole.role_id == CHAIRMAN_ROLE_ID)
    )
    chairmen = {department_id: user_id for department_id, user_id in chairman_rows}
    rooms: dict[uuid.UUID, list[SampleRoom]] = defaultdict(list)
    rows = await db.execute(
        select(Building.department_id, Room.id, Floor.id, Building.id, Room.room_number)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Building, Building.id == Floor.building_id)
        .where(Room.is_active, Floor.is_active, Building.is_active)
        .order_by(Building.name, Floor.floor_number, Room.room_number)
    )
    for department_id, *room in rows:
        rooms[department_id].append(SampleRoom(*room))
    departments = (
        await db.scalars(select(Department).where(Department.is_active).order_by(Department.code))
    ).all()
    ready = [d for d in departments if d.id in chairmen and rooms[d.id]]
    if not ready:
        raise SampleDataError("No active department has both a chairman and rooms")
    teachers = await _create_teachers(db, ready, now)
    return [
        SampleDepartment(d.id, d.code, chairmen[d.id], teachers[d.id], tuple(rooms[d.id]))
        for d in ready
    ]


async def _reserve_numbers(
    db: AsyncSession, issues: list[SampleIssue], codes: dict[uuid.UUID, str]
) -> list[str]:
    """Issue numbers in order of creation, taken from the same counters as real issues."""
    needed: dict[tuple[uuid.UUID, int], int] = defaultdict(int)
    for issue in issues:
        needed[issue.department_id, issue.created_at.year] += 1
    next_value = {}
    for (department_id, year), amount in sorted(needed.items()):
        last = await db.scalar(
            pg_insert(IssueCounter)
            .values(department_id=department_id, year=year, last_value=amount)
            .on_conflict_do_update(
                index_elements=[IssueCounter.department_id, IssueCounter.year],
                set_={"last_value": IssueCounter.last_value + amount},
            )
            .returning(IssueCounter.last_value)
        )
        next_value[department_id, year] = last - amount + 1
    numbers = []
    for issue in issues:
        key = (issue.department_id, issue.created_at.year)
        numbers.append(f"{codes[issue.department_id]}-{key[1]}-{next_value[key]:05d}")
        next_value[key] += 1
    return numbers


def _issue_row(issue: SampleIssue, number: str) -> dict:
    return {
        "id": issue.id,
        "issue_number": number,
        "department_id": issue.department_id,
        "building_id": issue.building_id,
        "floor_id": issue.floor_id,
        "room_id": issue.room_id,
        "category_id": issue.category_id,
        "created_by": issue.created_by,
        "title": issue.title,
        "description": issue.description,
        "priority": issue.priority.value,
        "status": issue.status.value,
        "estimated_cost": issue.estimated_cost,
        "requested_budget": issue.requested_budget,
        "justification": issue.justification,
        "duplicate_of_id": issue.duplicate_of_id,
        "resolved_at": issue.resolved_at,
        "closed_at": issue.closed_at,
        "created_at": issue.created_at,
        "updated_at": issue.events[-1].at,
    }


def _history_rows(issue: SampleIssue) -> list[dict]:
    return [
        {
            "issue_id": issue.id,
            "changed_by": event.changed_by,
            "old_status": event.old_status.value if event.old_status else None,
            "new_status": event.new_status.value,
            "reason": event.reason,
            "created_at": event.at,
        }
        for event in issue.events
    ]


async def _insert_all(db: AsyncSession, model, rows: list[dict]) -> None:
    # Without render_nulls, rows with different empty columns become separate statements:
    # thousands of round-trips to a remote database.
    statement = insert(model).execution_options(render_nulls=True)
    for batch in batched(rows, BATCH_ROWS):
        await db.execute(statement, list(batch))


async def seed_sample(db: AsyncSession, *, now: datetime, count: int = DEFAULT_COUNT) -> int:
    """Add `count` sample issues; the caller commits. Refuses to run on top of older ones."""
    if await db.scalar(select(func.count()).select_from(User).where(IS_SAMPLE_USER)):
        raise SampleDataError("Sample data is already loaded; run purge-sample first")
    categories = [
        SampleCategory(*row)
        for row in await db.execute(
            select(IssueCategory.id, IssueCategory.name, IssueCategory.is_financial)
            .where(IssueCategory.is_active)
            .order_by(IssueCategory.name)
        )
    ]
    if not categories:
        raise SampleDataError("There are no active issue categories")
    departments = await _load_departments(db, now)
    issues = generate(departments, categories, now=now, count=count)
    numbers = await _reserve_numbers(db, issues, {d.id: d.code for d in departments})
    rows = [_issue_row(issue, number) for issue, number in zip(issues, numbers, strict=True)]
    await _insert_all(db, Issue, rows)
    await _insert_all(
        db, IssueStatusHistory, [row for issue in issues for row in _history_rows(issue)]
    )
    return len(issues)


async def _real_work(db: AsyncSession) -> list[str]:
    """What people added to sample issues, and real issues that refer to them."""
    issue_ids = _sample_issue_ids()
    changed_later = (
        select(IssueStatusHistory.id)
        .join(Issue, Issue.id == IssueStatusHistory.issue_id)
        .join(User, User.id == Issue.created_by)
        .where(IS_SAMPLE_USER, IssueStatusHistory.created_at > User.created_at)
    )
    checks = [
        ("status change", IssueStatusHistory, IssueStatusHistory.id.in_(changed_later)),
        ("priority or category change", IssueChange, IssueChange.issue_id.in_(issue_ids)),
        ("comment", IssueComment, IssueComment.issue_id.in_(issue_ids)),
        ("photo or video", IssueImage, IssueImage.issue_id.in_(issue_ids)),
        ("document", IssueDocument, IssueDocument.issue_id.in_(issue_ids)),
        (
            "real issue marked as a duplicate of a sample one",
            Issue,
            Issue.duplicate_of_id.in_(issue_ids) & Issue.created_by.not_in(sample_user_ids()),
        ),
    ]
    found = []
    for label, model, condition in checks:
        amount = await db.scalar(select(func.count()).select_from(model).where(condition))
        if amount:
            found.append(f"{amount} {label}")
    return found


async def purge_sample(
    db: AsyncSession, storage: ObjectStorage, *, force: bool = False
) -> PurgeResult:
    """Delete the sample issues and teachers, and commit.

    Stops if people added anything to them, unless `force`. Issue numbers are not reused.
    """
    attached = await _real_work(db)
    if attached and not force:
        raise SampleDataError(f"Sample issues have real work attached: {', '.join(attached)}")
    issue_ids = _sample_issue_ids()
    keys = [
        *await db.scalars(select(IssueImage.object_key).where(IssueImage.issue_id.in_(issue_ids))),
        *await db.scalars(
            select(IssueDocument.object_key).where(IssueDocument.issue_id.in_(issue_ids))
        ),
    ]
    await db.execute(delete(Upload).where(Upload.issue_id.in_(issue_ids)))
    issues = await db.execute(delete(Issue).where(Issue.created_by.in_(sample_user_ids())))
    users = await db.execute(delete(User).where(IS_SAMPLE_USER))
    await db.commit()
    # After the commit: a failed transaction must not leave records without their files.
    for key in keys:
        try:
            await storage.delete(key)
        except Exception:  # keep going: the record is gone, so the key is only known here
            logger.exception("could not delete stored file %s", key)
    return PurgeResult(issues=issues.rowcount, users=users.rowcount)
