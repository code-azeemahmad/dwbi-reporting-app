from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Issue
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_user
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


async def test_officer_dashboard_is_department_scoped(db: AsyncSession, login_as: LoginAs) -> None:
    a = await make_dept(db)
    b = await make_dept(db)
    issue = await create_issue(await login_as(a.teacher), a, priority="critical")
    await create_issue(await login_as(b.teacher), b)
    officer = await login_as(a.officer)
    await set_status(officer, issue["id"], "under_review")

    body = (await officer.get(f"{API}/dashboard/officer")).json()
    foreign = await officer.get(
        f"{API}/dashboard/officer", params={"department_id": str(b.loc.department.id)}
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
    officer = await login_as(d.officer)

    assert (await teacher.get(f"{API}/dashboard/officer")).status_code == 403
    assert (await officer.get(f"{API}/dashboard/chairman")).status_code == 403
    assert (await officer.get(f"{API}/dashboard/admin")).status_code == 403
    assert (await teacher.get(f"{API}/dashboard/maintenance")).status_code == 403


async def test_admin_dashboard_counts(db: AsyncSession, login_as: LoginAs) -> None:
    await make_dept(db)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    body = (await admin.get(f"{API}/dashboard/admin")).json()

    assert body["departments"] == 1 and body["rooms"] == 1 and body["users"] == 6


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
