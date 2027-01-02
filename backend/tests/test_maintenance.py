"""The maintenance officer: receiving issues, allocating workers, reporting back (ADR-024)."""

import uuid
from dataclasses import dataclass

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IssueAssignment, Notification, User
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_user
from tests.issue_helpers import API, Dept, approved_issue, create_issue, make_dept, set_status

OFFICER = (RoleName.MAINTENANCE_OFFICER, None)


@dataclass
class Job:
    dept: Dept
    id: str
    chairman: AsyncClient
    officer: AsyncClient
    officer_user: User

    @property
    def url(self) -> str:
        return f"{API}/issues/{self.id}"


async def send(client: AsyncClient, issue_id: str, officer: User, instructions: str | None = None):
    body = {"officer_id": str(officer.id), "instructions": instructions}
    return await client.post(f"{API}/issues/{issue_id}/assignment", json=body)


async def start(client: AsyncClient, issue_id: str, workers: int | None = 3):
    body = {"status": "in_progress", "worker_count": workers}
    return await client.patch(f"{API}/issues/{issue_id}/status", json=body)


@pytest.fixture
async def job(db: AsyncSession, login_as: LoginAs) -> Job:
    """An issue sent to an officer who has not started yet."""
    d = await make_dept(db)
    officer_user = await make_user(db, OFFICER)
    issue, chairman = await approved_issue(d, login_as)
    response = await send(chairman, issue["id"], officer_user, "Bring a ladder")
    assert response.status_code == 200, response.text
    return Job(d, issue["id"], chairman, await login_as(officer_user), officer_user)


async def titles(client: AsyncClient) -> list[str]:
    return [n["title"] for n in (await client.get(f"{API}/notifications")).json()["items"]]


async def heard(db: AsyncSession, user: User) -> list[str]:
    """Everything a person was notified of, whether or not they can still sign in."""
    rows = await db.execute(
        select(Notification.title, Notification.message).where(Notification.recipient_id == user.id)
    )
    return sorted(f"{title}: {message}" for title, message in rows)


# The whole path ----------------------------------------------------------------------


async def test_issue_goes_from_teacher_to_officer_and_back(job: Job, login_as: LoginAs) -> None:
    sent = (await job.officer.get(job.url)).json()
    assert sent["status"] == "assigned"
    assert sent["assignment"]["officer"]["id"] == str(job.officer_user.id)
    assert sent["assignment"]["instructions"] == "Bring a ladder"
    assert sent["permissions"]["allowed_transitions"] == ["approved", "in_progress"]
    assert any("sent to you" in t for t in await titles(job.officer))

    started = await start(job.officer, job.id, workers=3)
    assert started.status_code == 200, started.text
    assert started.json()["assignment"]["worker_count"] == 3
    assert started.json()["assignment"]["started_at"] is not None

    updated = await job.officer.patch(
        f"{job.url}/assignment", json={"worker_count": 5, "note": "Wiring is worse than expected"}
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["assignment"]["worker_count"] == 5
    assert any("Progress" in t for t in await titles(job.chairman))

    assert (await set_status(job.officer, job.id, "resolved")).status_code == 200
    assert (await set_status(job.chairman, job.id, "closed")).status_code == 200

    teacher = await login_as(job.dept.teacher)
    history = (await teacher.get(f"{job.url}/history")).json()
    assert [h["new_status"] for h in history] == [
        "submitted",
        "under_review",
        "approved",
        "assigned",
        "in_progress",
        "resolved",
        "closed",
    ]
    changes = (await teacher.get(f"{job.url}/changes")).json()
    assert [(c["field"], c["old_value"], c["new_value"]) for c in changes] == [
        ("officer", "", job.officer_user.full_name),
        ("workers", "", "3"),
        ("workers", "3", "5"),
    ]


async def test_chairman_can_still_handle_an_issue_alone(
    db: AsyncSession, login_as: LoginAs
) -> None:
    issue, chairman = await approved_issue(await make_dept(db), login_as)
    started = await set_status(chairman, issue["id"], "in_progress")
    assert started.status_code == 200
    assert started.json()["assignment"] is None
    assert (await set_status(chairman, issue["id"], "resolved")).status_code == 200


# Sending -----------------------------------------------------------------------------


async def test_only_the_chairman_sends_issues(job: Job, db: AsyncSession, login_as: LoginAs):
    other = await make_user(db, OFFICER)
    teacher = await login_as(job.dept.teacher)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    for client in (teacher, admin, job.officer):
        assert (await send(client, job.id, other)).status_code == 403
    stranger = await login_as((await make_dept(db)).chairman)
    assert (await send(stranger, job.id, other)).status_code == 404


async def test_issue_is_sent_only_to_an_active_officer(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue, chairman = await approved_issue(d, login_as)
    inactive = await make_user(db, OFFICER, is_active=False)
    for person in (d.teacher, inactive, User(id=uuid.uuid4())):
        assert (await send(chairman, issue["id"], person)).status_code == 422


async def test_issue_must_be_approved_before_it_is_sent(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    officer = await make_user(db, OFFICER)
    issue = await create_issue(await login_as(d.teacher), d)
    chairman = await login_as(d.chairman)
    assert (await send(chairman, issue["id"], officer)).status_code == 409


async def test_work_started_without_an_officer_cannot_be_sent(
    db: AsyncSession, login_as: LoginAs
) -> None:
    officer = await make_user(db, OFFICER)
    issue, chairman = await approved_issue(await make_dept(db), login_as)
    await set_status(chairman, issue["id"], "in_progress")
    assert (await send(chairman, issue["id"], officer)).status_code == 409


async def test_status_route_cannot_send_without_an_officer(
    db: AsyncSession, login_as: LoginAs
) -> None:
    issue, chairman = await approved_issue(await make_dept(db), login_as)
    response = await set_status(chairman, issue["id"], "assigned")
    assert response.status_code == 422
    assert "officer" in response.json()["error"]["message"]


async def test_switching_officers_moves_access(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    await start(job.officer, job.id, workers=2)
    replacement = await make_user(db, OFFICER)
    response = await send(job.chairman, job.id, replacement)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_progress"
    assert response.json()["assignment"]["worker_count"] == 2  # the workers stay on site

    assert (await job.officer.get(job.url)).status_code == 404
    new = await login_as(replacement)
    assert (await set_status(new, job.id, "resolved")).status_code == 200
    changes = (await job.chairman.get(f"{job.url}/changes")).json()
    assert [(c["field"], c["new_value"]) for c in changes] == [
        ("officer", job.officer_user.full_name),
        ("workers", "2"),
        ("officer", replacement.full_name),
    ]
    active = select(func.count()).where(IssueAssignment.ended_at.is_(None))
    assert await db.scalar(active) == 1


async def test_sending_to_the_same_officer_again_is_refused(job: Job) -> None:
    assert (await send(job.chairman, job.id, job.officer_user)).status_code == 422


# Working -----------------------------------------------------------------------------


@pytest.mark.parametrize("workers", [None, 0, -1, 1001])
async def test_work_starts_only_with_workers(job: Job, workers: int | None) -> None:
    assert (await start(job.officer, job.id, workers)).status_code == 422


async def test_worker_count_belongs_to_starting_work(db: AsyncSession, login_as: LoginAs) -> None:
    issue, chairman = await approved_issue(await make_dept(db), login_as)
    assert (await start(chairman, issue["id"], 3)).status_code == 422


async def test_chairman_cannot_do_the_officers_steps(job: Job) -> None:
    assert (await start(job.chairman, job.id)).status_code == 403
    await start(job.officer, job.id)
    assert (await set_status(job.chairman, job.id, "resolved")).status_code == 403
    update = await job.chairman.patch(f"{job.url}/assignment", json={"worker_count": 9})
    assert update.status_code == 403


async def test_workers_change_only_while_work_runs(job: Job) -> None:
    body = {"worker_count": 4}
    assert (await job.officer.patch(f"{job.url}/assignment", json=body)).status_code == 403
    await start(job.officer, job.id)
    await set_status(job.officer, job.id, "resolved")
    assert (await job.officer.patch(f"{job.url}/assignment", json=body)).status_code == 403


async def test_officer_cannot_triage_or_close(job: Job) -> None:
    assert (await job.officer.patch(job.url, json={"priority": "low"})).status_code == 403
    await start(job.officer, job.id)
    await set_status(job.officer, job.id, "resolved")
    assert (await set_status(job.officer, job.id, "closed")).status_code == 403


@pytest.mark.parametrize("who", ["officer", "chairman"])
async def test_giving_back_ends_the_officers_access(job: Job, who: str) -> None:
    client = getattr(job, who)
    assert (await set_status(client, job.id, "approved")).status_code == 422  # no reason
    response = await set_status(client, job.id, "approved", "Needs a contractor")
    # The officer's own answer must not fail because the issue is no longer theirs.
    assert response.status_code == 200, response.text
    assert (await job.officer.get(job.url)).status_code == 404
    assert (await job.chairman.get(job.url)).json()["assignment"] is None


async def test_reopening_ends_the_assignment(job: Job, login_as: LoginAs) -> None:
    await start(job.officer, job.id)
    await set_status(job.officer, job.id, "resolved")
    assert (await job.officer.get(job.url)).status_code == 200  # a finished job stays visible
    teacher = await login_as(job.dept.teacher)
    assert (await set_status(teacher, job.id, "under_review", "Still broken")).status_code == 200
    assert (await job.officer.get(job.url)).status_code == 404


# Isolation ---------------------------------------------------------------------------


async def test_officer_sees_only_their_own_issues(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    unsent = await create_issue(await login_as(job.dept.teacher), job.dept)
    listed = (await job.officer.get(f"{API}/issues")).json()
    assert [i["id"] for i in listed["items"]] == [job.id]
    assert (await job.officer.get(f"{API}/issues/{unsent['id']}")).status_code == 404
    other = await login_as(await make_user(db, OFFICER))
    assert (await other.get(f"{API}/issues")).json()["total"] == 0
    for path in ("", "/history", "/comments", "/images", "/changes", "/documents"):
        assert (await other.get(f"{job.url}{path}")).status_code == 404


async def test_losing_the_role_ends_access(job: Job, db: AsyncSession, login_as: LoginAs) -> None:
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    grants = [{"role": "teacher", "department_id": str(job.dept.loc.department.id)}]
    url = f"{API}/users/{job.officer_user.id}"
    assert (await admin.patch(url, json={"roles": grants})).status_code == 200
    assert (await job.officer.get(job.url)).status_code == 404


@pytest.mark.parametrize("how", ["role", "account"])
async def test_a_former_officer_hears_nothing_more(
    job: Job, db: AsyncSession, login_as: LoginAs, how: str
) -> None:
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    url = f"{API}/users/{job.officer_user.id}"
    if how == "role":
        grants = [{"role": "teacher", "department_id": str(job.dept.loc.department.id)}]
        assert (await admin.patch(url, json={"roles": grants})).status_code == 200
    else:
        response = await admin.patch(f"{url}/status", json={"is_active": False})
        assert response.status_code == 200

    detail = (await job.chairman.get(job.url)).json()
    assert detail["assignment"]["officer_available"] is False
    assert detail["permissions"]["can_comment_maintenance"] is False
    assert detail["permissions"]["can_assign"] is True  # so that the work can go on

    before = await heard(db, job.officer_user)
    comments = f"{job.url}/comments"
    shared = {"content": "For everyone", "visibility": "reporter_visible"}
    assert (await job.chairman.post(comments, json=shared)).status_code == 201
    taken_back = await set_status(job.chairman, job.id, "approved", "The officer has left")
    assert taken_back.status_code == 200
    assert await heard(db, job.officer_user) == before


async def test_chairman_can_finish_what_a_former_officer_started(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    assert (await start(job.officer, job.id)).status_code == 200
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    url = f"{API}/users/{job.officer_user.id}/status"
    assert (await admin.patch(url, json={"is_active": False})).status_code == 200
    assert (await set_status(job.chairman, job.id, "resolved")).status_code == 200


async def test_officer_does_not_get_the_reason_for_reopening(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    assert (await start(job.officer, job.id)).status_code == 200
    assert (await set_status(job.officer, job.id, "resolved")).status_code == 200
    teacher = await login_as(job.dept.teacher)
    assert (await set_status(teacher, job.id, "under_review", "SECRET words")).status_code == 200
    messages = await heard(db, job.officer_user)
    assert any("was reopened" in m for m in messages)
    assert not any("SECRET" in m for m in messages)


async def test_officer_has_no_analytics_reports_or_other_dashboards(job: Job) -> None:
    for path in ("/analytics/model", "/dashboard/chairman", "/dashboard/management"):
        assert (await job.officer.get(f"{API}{path}")).status_code == 403
    assert (await job.officer.get(f"{API}/dashboard/admin")).status_code == 403
    body = {
        "department_id": str(job.dept.loc.department.id),
        "building_id": str(job.dept.loc.building.id),
        "floor_id": str(job.dept.loc.floor.id),
        "category_id": str(job.dept.category.id),
        "title": "Broken lamp",
        "description": "x",
    }
    assert (await job.officer.post(f"{API}/issues", json=body)).status_code == 403


# Talking to each other ---------------------------------------------------------------


async def test_maintenance_comments_stay_between_chairman_and_officer(
    job: Job, login_as: LoginAs
) -> None:
    url = f"{job.url}/comments"
    for client, text in ((job.officer, "Parts ordered"), (job.chairman, "Thank you")):
        body = {"content": text, "visibility": "maintenance"}
        assert (await client.post(url, json=body)).status_code == 201
    private = {"content": "Budget worry", "visibility": "internal"}
    assert (await job.chairman.post(url, json=private)).status_code == 201

    teacher = await login_as(job.dept.teacher)
    assert (await teacher.get(url)).json() == []
    seen = [c["content"] for c in (await job.officer.get(url)).json()]
    assert seen == ["Parts ordered", "Thank you"]  # never the chairman's private notes
    assert len((await job.chairman.get(url)).json()) == 3
    assert not any("comment" in t for t in await titles(teacher))
    assert any("comment" in t for t in await titles(job.officer))


async def test_comment_visibility_is_limited_by_role(job: Job, login_as: LoginAs) -> None:
    url = f"{job.url}/comments"
    teacher = await login_as(job.dept.teacher)
    denied = [(job.officer, "internal"), (teacher, "maintenance"), (teacher, "internal")]
    for client, visibility in denied:
        body = {"content": "x", "visibility": visibility}
        assert (await client.post(url, json=body)).status_code == 403


async def test_reporter_sees_the_officer_but_not_the_instructions(
    job: Job, login_as: LoginAs
) -> None:
    teacher = await login_as(job.dept.teacher)
    assignment = (await teacher.get(job.url)).json()["assignment"]
    assert assignment["officer"]["full_name"] == job.officer_user.full_name
    assert assignment["instructions"] is None


# Overview ----------------------------------------------------------------------------


async def test_officer_directory_shows_open_jobs(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    await make_user(db, OFFICER, is_active=False)
    officers = (await job.chairman.get(f"{API}/maintenance/officers")).json()
    assert officers == [
        {
            "id": str(job.officer_user.id),
            "full_name": job.officer_user.full_name,
            "open_jobs": 1,
        }
    ]
    for client in (await login_as(job.dept.teacher), job.officer):
        assert (await client.get(f"{API}/maintenance/officers")).status_code == 403


async def test_maintenance_dashboard_counts_own_jobs(job: Job, login_as: LoginAs) -> None:
    url = f"{API}/dashboard/maintenance"
    before = (await job.officer.get(url)).json()
    assert (before["new"], before["in_progress"], before["workers"]) == (1, 0, 0)
    await start(job.officer, job.id, 4)
    after = (await job.officer.get(url)).json()
    assert (after["new"], after["in_progress"], after["workers"]) == (0, 1, 4)
    assert [i["id"] for i in after["jobs"]] == [job.id]
    assert (await job.chairman.get(url)).status_code == 403
    management = (await job.chairman.get(f"{API}/dashboard/management")).json()
    assert management["assigned"] == 0
    assert management["in_progress"] == 1


async def test_officer_role_takes_no_department(
    job: Job, db: AsyncSession, login_as: LoginAs
) -> None:
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    body = {
        "full_name": "Central Office",
        "email": "central@example.edu",
        "password": "a-long-enough-password",
    }
    dept = str(job.dept.loc.department.id)
    wrong = [{"role": "maintenance_officer", "department_id": dept}]
    assert (await admin.post(f"{API}/users", json=body | {"roles": wrong})).status_code == 422
    right = [{"role": "maintenance_officer", "department_id": None}]
    assert (await admin.post(f"{API}/users", json=body | {"roles": right})).status_code == 201
