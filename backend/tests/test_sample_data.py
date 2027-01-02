"""Sample data (ADR-018): realistic, legal under the workflow rules, and fully removable."""

import csv
import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Department,
    Issue,
    IssueChange,
    IssueComment,
    IssueCounter,
    IssueImage,
    IssueStatusHistory,
    Notification,
    User,
)
from app.models.enums import CommentVisibility, IssueStatus, RoleName
from app.seed import seeder
from app.seed.sample import loader, sources
from app.seed.sample.generator import SampleCategory, SampleDepartment, SampleRoom, generate
from app.services import workflow
from tests.factories import make_category, make_location, make_user

NOW = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
PASSWORD = "long-enough-password"


def _departments(count: int = 3) -> list[SampleDepartment]:
    return [
        SampleDepartment(
            id=uuid.UUID(int=n + 1),
            code=f"D{n}",
            chairman_id=uuid.UUID(int=100 + n),
            teacher_ids=(uuid.UUID(int=200 + n), uuid.UUID(int=300 + n)),
            rooms=tuple(
                SampleRoom(
                    uuid.UUID(int=1000 * (n + 1) + r), uuid.UUID(int=50), uuid.UUID(int=60), f"R{r}"
                )
                for r in range(10)
            ),
        )
        for n in range(count)
    ]


CATEGORIES = [
    SampleCategory(uuid.UUID(int=900), "Plumbing", False),
    SampleCategory(uuid.UUID(int=901), "Furniture", False),
    SampleCategory(uuid.UUID(int=902), "Financial", True),
    SampleCategory(uuid.UUID(int=903), "Added by an administrator", False),
]


def _generate(count: int = 1500, **kwargs):
    return generate(_departments(), CATEGORIES, now=NOW, count=count, **kwargs)


# Generator (no database) -------------------------------------------------------------


def test_the_same_seed_gives_the_same_issues() -> None:
    assert _generate(200) == _generate(200)
    assert _generate(200) != _generate(200, seed=1)


def test_every_history_follows_the_workflow_rules() -> None:
    chairman_of = {d.id: d.chairman_id for d in _departments()}
    for issue in _generate():
        first, *rest = issue.events
        assert (first.old_status, first.new_status) == (None, IssueStatus.SUBMITTED)
        assert first.changed_by == issue.created_by
        assert first.at == issue.created_at
        previous = first
        for event in rest:
            assert event.old_status == previous.new_status
            assert event.at > previous.at
            actor = workflow.ActorContext(
                is_chairman=event.changed_by == chairman_of[issue.department_id],
                is_reporter=event.changed_by == issue.created_by,
            )
            workflow.check_transition(actor, event.old_status, event.new_status, event.reason)
            previous = event
        assert issue.status == previous.new_status
        assert previous.at <= NOW


def test_milestones_match_the_history() -> None:
    for issue in _generate():
        last_review = max(
            (e.at for e in issue.events if e.new_status == IssueStatus.UNDER_REVIEW),
            default=issue.created_at,
        )
        reached = {e.new_status: e.at for e in issue.events if e.at >= last_review}
        assert issue.resolved_at == reached.get(IssueStatus.RESOLVED)
        assert issue.closed_at == reached.get(IssueStatus.CLOSED)


def test_the_data_has_patterns_worth_analysing() -> None:
    issues = _generate(4000)
    statuses = Counter(i.status for i in issues)
    # The sample chairmen handle repairs themselves; nothing waits for an officer.
    assert set(statuses) == set(IssueStatus) - {IssueStatus.ASSIGNED}
    assert any(workflow.is_reopen(e.old_status, e.new_status) for i in issues for e in i.events[1:])

    plumbing = Counter(
        i.created_at.month
        for i in issues
        if i.category_id == CATEGORIES[0].id and i.created_at.year == 2026
    )
    assert plumbing[8] > 1.5 * plumbing[4]  # monsoon against spring

    per_room = Counter(i.room_id for i in issues if i.room_id)
    assert max(per_room.values()) > 2 * (sum(per_room.values()) / len(per_room))

    days = defaultdict(list)
    for i in issues:
        if i.resolved_at:
            days[i.department_id].append((i.resolved_at - i.created_at).total_seconds())
    means = sorted(sum(v) / len(v) for v in days.values())
    assert means[-1] > 1.3 * means[0]


def test_financial_fields_only_on_financial_issues() -> None:
    for issue in _generate():
        if issue.category_id == CATEGORIES[2].id:
            assert 0 < issue.estimated_cost <= issue.requested_budget
            assert issue.justification
        else:
            assert issue.room_id is not None
            assert issue.estimated_cost is issue.requested_budget is issue.justification is None


def test_duplicates_point_to_an_earlier_issue_of_the_same_department() -> None:
    issues = _generate()
    by_id = {i.id: i for i in issues}
    duplicates = [i for i in issues if i.status == IssueStatus.DUPLICATE]
    assert duplicates
    for issue in duplicates:
        original = by_id[issue.duplicate_of_id]
        assert original.created_at < issue.created_at
        assert original.department_id == issue.department_id


def test_window_is_eighteen_months() -> None:
    dates = [i.created_at for i in _generate()]
    assert max(dates) <= NOW
    assert NOW - timedelta(days=560) < min(dates) < NOW - timedelta(days=500)


# Loading and removal -----------------------------------------------------------------


async def _organization(db: AsyncSession) -> dict[str, Department]:
    departments = await seeder.seed_organization(db)
    await seeder.seed_categories(db)
    await seeder.seed_demo_users(db, departments, PASSWORD)
    await db.commit()
    return departments


async def _count(db: AsyncSession, model, *conds) -> int:
    return await db.scalar(select(func.count()).select_from(model).where(*conds)) or 0


async def test_seeding_covers_every_department_without_sign_in_or_notifications(
    db: AsyncSession, anon
) -> None:
    departments = await _organization(db)

    loaded = await loader.seed_sample(db, now=NOW, count=600)
    await db.commit()

    assert loaded == await _count(db, Issue) == 600
    assert await db.scalar(select(func.count(func.distinct(Issue.department_id)))) == len(
        departments
    )
    assert await _count(db, IssueStatusHistory) > 600
    assert await _count(db, Notification) == 0
    teachers = (await db.scalars(select(User).where(loader.IS_SAMPLE_USER))).all()
    assert teachers and not any(t.is_active for t in teachers)
    response = await anon.post(
        "/api/v1/auth/login", json={"email": teachers[0].email, "password": PASSWORD}
    )
    # 422: the reserved .invalid domain is not even accepted as an address.
    assert response.status_code in {401, 422}


async def test_issue_numbers_continue_after_real_ones(db: AsyncSession) -> None:
    departments = await _organization(db)
    db.add(IssueCounter(department_id=departments["CSE"].id, year=2026, last_value=41))
    await db.commit()

    await loader.seed_sample(db, now=NOW, count=600)
    await db.commit()

    numbers = sorted(
        await db.scalars(select(Issue.issue_number).where(Issue.issue_number.like("CSE-2026-%")))
    )
    assert numbers[0] == "CSE-2026-00042"
    counter = await db.scalar(
        select(IssueCounter.last_value).where(
            IssueCounter.department_id == departments["CSE"].id, IssueCounter.year == 2026
        )
    )
    assert numbers[-1] == f"CSE-2026-{counter:05d}"
    assert counter == 41 + len(numbers)


async def test_loading_needs_few_statements(db: AsyncSession, app) -> None:
    """Each statement is a round-trip, and the issue counters stay locked meanwhile."""
    await _organization(db)
    statements = []
    engine = db.get_bind()

    def count(conn, cursor, statement, *_) -> None:
        statements.append(statement)

    sa_event.listen(engine, "before_cursor_execute", count)
    try:
        await loader.seed_sample(db, now=NOW, count=600)
    finally:
        sa_event.remove(engine, "before_cursor_execute", count)

    assert len(statements) < 80


async def test_seeding_twice_is_refused(db: AsyncSession) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=50)
    await db.commit()

    with pytest.raises(loader.SampleDataError, match="already"):
        await loader.seed_sample(db, now=NOW, count=50)


async def test_departments_without_a_chairman_or_rooms_are_skipped(db: AsyncSession) -> None:
    ready = await make_location(db, "RDY")
    await make_user(db, (RoleName.CHAIRMAN, ready.department.id))
    await make_location(db, "NOCH")
    await make_category(db, "Plumbing")

    await loader.seed_sample(db, now=NOW, count=30)

    used = set(await db.scalars(select(Issue.department_id)))
    assert used == {ready.department.id}


async def _real_issue(db: AsyncSession, reporter: User, like: Issue, **extra) -> Issue:
    issue = Issue(
        issue_number=f"REAL-{uuid.uuid4().hex[:6]}",
        department_id=like.department_id,
        category_id=like.category_id,
        created_by=reporter.id,
        title="Real",
        description="Real",
        priority="low",
        status="submitted",
        **extra,
    )
    db.add(issue)
    await db.commit()
    return issue


async def test_purge_removes_only_sample_data(db: AsyncSession, app) -> None:
    await _organization(db)
    users_before = await _count(db, User)
    await loader.seed_sample(db, now=NOW, count=100)
    await db.commit()
    reporter = await make_user(db)
    real = await _real_issue(db, reporter, await db.scalar(select(Issue).limit(1)))

    result = await loader.purge_sample(db, app.state.storage)

    assert result.issues == 100
    assert list(await db.scalars(select(Issue.id))) == [real.id]
    assert await _count(db, IssueStatusHistory) == 0
    assert await _count(db, User) == users_before + 1


async def test_purge_stops_when_real_work_is_attached(db: AsyncSession, app) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=50)
    await db.commit()
    reporter = await make_user(db)
    sample = await db.scalar(select(Issue).limit(1))
    db.add(
        IssueComment(
            issue_id=sample.id,
            user_id=reporter.id,
            content="A real comment",
            visibility=CommentVisibility.INTERNAL,
        )
    )
    linked = await _real_issue(db, reporter, sample, duplicate_of_id=sample.id)

    with pytest.raises(loader.SampleDataError, match="1 comment.*1 real issue"):
        await loader.purge_sample(db, app.state.storage)
    assert await _count(db, Issue) == 51

    await loader.purge_sample(db, app.state.storage, force=True)
    await db.refresh(linked)
    assert linked.duplicate_of_id is None
    assert await _count(db, Issue) == 1


async def test_purge_stops_when_a_person_changed_a_status(db: AsyncSession, app) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=50)
    issue = await db.scalar(select(Issue).limit(1))
    db.add(
        IssueStatusHistory(
            issue_id=issue.id,
            changed_by=(await make_user(db)).id,
            old_status="submitted",
            new_status="under_review",
        )
    )
    await db.commit()

    with pytest.raises(loader.SampleDataError, match="1 status change"):
        await loader.purge_sample(db, app.state.storage)
    assert await _count(db, Issue) == 50


async def test_purge_stops_when_a_person_changed_a_priority(db: AsyncSession, app) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=50)
    issue = await db.scalar(select(Issue).limit(1))
    db.add(
        IssueChange(
            issue_id=issue.id,
            changed_by=(await make_user(db)).id,
            field="priority",
            old_value="low",
            new_value="high",
        )
    )
    await db.commit()

    with pytest.raises(loader.SampleDataError, match="1 priority or category change"):
        await loader.purge_sample(db, app.state.storage)


async def test_purge_survives_a_storage_failure(db: AsyncSession, app) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=20)
    sample = await db.scalar(select(Issue).limit(1))
    for key in ("images/a.png", "images/b.png"):
        db.add(
            IssueImage(
                issue_id=sample.id,
                uploaded_by=sample.created_by,
                object_key=key,
                original_filename="a.png",
                content_type="image/png",
                file_size=1,
            )
        )
    await db.commit()
    tried = []

    class BrokenStorage:
        async def delete(self, key: str) -> None:
            tried.append(key)
            raise OSError("unreachable")

    await loader.purge_sample(db, BrokenStorage(), force=True)

    assert sorted(tried) == ["images/a.png", "images/b.png"]
    assert await _count(db, Issue) == 0


# CSV sources -------------------------------------------------------------------------


def _read(path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


async def test_csv_sources_describe_rooms_and_repairs(db: AsyncSession, tmp_path) -> None:
    await _organization(db)
    await loader.seed_sample(db, now=NOW, count=300)
    await db.commit()

    (tmp_path / "room_register_2020-01-01.csv").write_text("from an earlier sample")
    paths = await sources.export_sources(db, tmp_path)
    assert set(tmp_path.iterdir()) == set(paths)
    first = {p.name: p.read_bytes() for p in paths}
    again = await sources.export_sources(db, tmp_path)

    assert {p.name: p.read_bytes() for p in again} == first
    old, new = (_read(p) for p in paths if p.name.startswith("room_register"))
    assert len(old) == len(new) == 174
    changed = [a for a, b in zip(old, new, strict=True) if a["capacity"] != b["capacity"]]
    assert 0 < len(changed) < 40

    orders = _read(next(p for p in paths if p.name.startswith("work_orders")))
    numbers = set(await db.scalars(select(Issue.issue_number)))
    assert orders and {o["issue_number"] for o in orders} <= numbers
    assert len({o["work_order_no"] for o in orders}) == len(orders)
    for order in orders:
        assert float(order["labour_cost"]) > 0 and float(order["material_cost"]) >= 0
        assert order["completed_on"] == "" or order["completed_on"] >= order["started_on"]
