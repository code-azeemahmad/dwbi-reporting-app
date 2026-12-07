"""Acceptance invariants: reporter privacy and department isolation."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_user
from tests.issue_helpers import API, approved_issue, create_issue, make_dept, set_status


async def test_teacher_cannot_read_another_teachers_report(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    owner = await login_as(d.teacher)
    issue = await create_issue(owner, d)
    other = await login_as(d.teacher2)

    for suffix in ("", "/history", "/images", "/comments"):
        response = await other.get(f"{API}/issues/{issue['id']}{suffix}")
        assert response.status_code == 404, suffix
    listing = (await other.get(f"{API}/issues")).json()
    assert listing["total"] == 0


async def test_officer_cannot_access_other_department(db: AsyncSession, login_as: LoginAs) -> None:
    a = await make_dept(db)
    b = await make_dept(db)
    issue = await create_issue(await login_as(a.teacher), a)
    officer_b = await login_as(b.officer)

    detail = await officer_b.get(f"{API}/issues/{issue['id']}")
    change = await set_status(officer_b, issue["id"], "under_review")
    listing = await officer_b.get(
        f"{API}/issues", params={"department_id": str(a.loc.department.id)}
    )

    assert detail.status_code == 404
    assert change.status_code == 404
    assert listing.json()["total"] == 0


async def test_officer_sees_all_issues_in_own_department(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    await create_issue(await login_as(d.teacher), d)
    await create_issue(await login_as(d.teacher2), d)

    listing = (await (await login_as(d.officer)).get(f"{API}/issues")).json()

    assert listing["total"] == 2


async def test_maintenance_staff_sees_only_assigned_issues(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await approved_issue(d, login_as)
    await create_issue(await login_as(d.teacher), d)  # never assigned
    staff = await login_as(d.staff)
    assert (await staff.get(f"{API}/issues")).json()["total"] == 0

    await officer.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(d.staff.id)}
    )

    listing = (await staff.get(f"{API}/issues")).json()
    assert [i["id"] for i in listing["items"]] == [issue["id"]]


async def test_admin_has_read_only_system_wide_visibility(
    db: AsyncSession, login_as: LoginAs
) -> None:
    a = await make_dept(db)
    b = await make_dept(db)
    await create_issue(await login_as(a.teacher), a)
    issue_b = await create_issue(await login_as(b.teacher), b)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    assert (await admin.get(f"{API}/issues")).json()["total"] == 2
    detail = (await admin.get(f"{API}/issues/{issue_b['id']}")).json()
    assert detail["permissions"]["allowed_transitions"] == []


async def test_list_filters_and_pagination(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    for title in ("Light flickers", "Chair broken", "Light out"):
        await create_issue(teacher, d, title=title)

    page = (await teacher.get(f"{API}/issues", params={"page_size": 2})).json()
    search = (await teacher.get(f"{API}/issues", params={"q": "light"})).json()

    assert page["total"] == 3 and len(page["items"]) == 2
    assert search["total"] == 2
