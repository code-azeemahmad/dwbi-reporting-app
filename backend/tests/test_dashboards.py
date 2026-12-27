from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Department, Issue, User
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_location, make_user
from tests.issue_helpers import API, create_issue, make_dept, set_status


async def test_teacher_dashboard_counts_only_own_reports(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    await create_issue(teacher, d)
    await create_issue(await login_as(d.teacher2), d)

    body = (await teacher.get(f"{API}/dashboard/teacher")).json()

    assert body["total"] == 1 and body["pending"] == 1
    assert len(body["recent"]) == 1


async def test_management_dashboard_is_department_scoped(
    db: AsyncSession, login_as: LoginAs
) -> None:
    a = await make_dept(db)
    b = await make_dept(db)
    issue = await create_issue(await login_as(a.teacher), a, priority="critical")
    await create_issue(await login_as(b.teacher), b)
    chairman = await login_as(a.chairman)
    await set_status(chairman, issue["id"], "under_review")

    body = (await chairman.get(f"{API}/dashboard/management")).json()
    foreign = await chairman.get(
        f"{API}/dashboard/management", params={"department_id": str(b.loc.department.id)}
    )

    assert body["total"] == 1
    assert body["under_review"] == 1 and body["critical_open"] == 1
    assert foreign.status_code == 403


async def test_chairman_dashboard_aggregates_and_delays(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    old = await create_issue(teacher, d, priority="high")
    await create_issue(teacher, d, priority="critical")
    await db.execute(
        update(Issue)
        .where(Issue.id == old["id"])
        .values(created_at=datetime.now(UTC) - timedelta(days=30))
    )
    await db.commit()

    body = (await (await login_as(d.chairman)).get(f"{API}/dashboard/chairman")).json()

    assert body["total"] == 2 and body["open"] == 2
    assert body["delayed_count"] == 1
    assert [i["id"] for i in body["delayed"]] == [old["id"]]
    assert len(body["critical_unresolved"]) == 1
    assert {c["key"]: c["count"] for c in body["by_priority"]}["critical"] == 1
    assert body["by_category"][0]["count"] == 2
    assert body["by_room"][0]["count"] == 2
    assert len(body["trend"]) == 6


async def test_role_dashboards_deny_other_roles(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)

    for board in ("management", "chairman", "admin"):
        assert (await teacher.get(f"{API}/dashboard/{board}")).status_code == 403, board
    assert (await chairman.get(f"{API}/dashboard/admin")).status_code == 403


async def test_admin_sees_how_many_departments_have_no_active_chairman(
    db: AsyncSession, login_as: LoginAs
) -> None:
    await make_dept(db)  # has a chairman
    await make_location(db)  # never had one
    deactivated = await make_dept(db)
    closed = await make_location(db)
    await db.execute(update(User).where(User.id == deactivated.chairman.id).values(is_active=False))
    await db.execute(
        update(Department).where(Department.id == closed.department.id).values(is_active=False)
    )
    await db.commit()
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    body = (await admin.get(f"{API}/dashboard/admin")).json()

    assert body["departments_without_chairman"] == 2


async def test_admin_dashboard_counts(db: AsyncSession, login_as: LoginAs) -> None:
    await make_dept(db)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    body = (await admin.get(f"{API}/dashboard/admin")).json()

    assert body["departments"] == 1 and body["rooms"] == 1 and body["users"] == 4


def test_trend_months_end_with_the_current_month() -> None:
    # Regression: approximating months as 31 days dropped the current month (Dec -> Jun..Nov).
    from app.services.dashboard_service import trend_month_starts

    starts = trend_month_starts(datetime(2026, 12, 7, 15, 0, tzinfo=UTC), 6)

    assert [s.strftime("%Y-%m") for s in starts] == [
        "2026-07",
        "2026-08",
        "2026-09",
        "2026-10",
        "2026-11",
        "2026-12",
    ]


def test_trend_months_cross_year_boundary() -> None:
    from app.services.dashboard_service import trend_month_starts

    starts = trend_month_starts(datetime(2027, 2, 28, tzinfo=UTC), 6)

    assert [s.strftime("%Y-%m") for s in starts][0] == "2026-09"
    assert starts[-1] == datetime(2027, 2, 1, tzinfo=UTC)


async def test_chairman_trend_counts_issues_reported_this_month(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    await create_issue(await login_as(d.teacher), d)
    chairman = await login_as(d.chairman)

    trend = (await chairman.get(f"{API}/dashboard/chairman")).json()["trend"]

    assert trend[-1]["month"] == datetime.now(UTC).strftime("%Y-%m")
    assert trend[-1]["reported"] == 1
