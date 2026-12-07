"""Reopening resolved or closed issues (owner decision 2026-12-07)."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification
from tests.conftest import LoginAs
from tests.issue_helpers import API, Dept, approved_issue, make_dept, set_status


async def _resolved_issue(d: Dept, login_as: LoginAs) -> tuple[dict, AsyncClient]:
    issue, officer = await approved_issue(d, login_as)
    staff = await login_as(d.staff)
    assigned = await officer.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(d.staff.id)}
    )
    assert assigned.status_code == 201
    assert (await set_status(staff, issue["id"], "in_progress")).status_code == 200
    assert (await set_status(staff, issue["id"], "resolved")).status_code == 200
    return issue, officer


async def test_reporter_reopens_closed_issue_with_reason(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await _resolved_issue(d, login_as)
    assert (await set_status(officer, issue["id"], "closed")).status_code == 200
    teacher = await login_as(d.teacher)

    response = await set_status(teacher, issue["id"], "under_review", "Light failed again")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "under_review"
    assert body["closed_at"] is None
    assert body["resolved_at"] is None
    history = (await teacher.get(f"{API}/issues/{issue['id']}/history")).json()
    assert history[-1]["old_status"] == "closed"
    assert history[-1]["new_status"] == "under_review"
    assert history[-1]["reason"] == "Light failed again"
    assert history[-1]["changed_by"]["id"] == str(d.teacher.id)


async def test_reopening_notifies_managers(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue, _ = await _resolved_issue(d, login_as)
    teacher = await login_as(d.teacher)
    before = set(
        await db.scalars(select(Notification.id).where(Notification.issue_id == issue["id"]))
    )

    assert (
        await set_status(teacher, issue["id"], "under_review", "Still broken")
    ).status_code == 200

    rows = await db.scalars(
        select(Notification.recipient_id).where(
            Notification.issue_id == issue["id"], Notification.id.not_in(before)
        )
    )
    recipients = set(rows)
    assert {d.officer.id, d.chairman.id} <= recipients
    assert d.teacher.id not in recipients  # the actor is not notified of their own change


async def test_reopening_ends_assignment_and_allows_reassignment(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await _resolved_issue(d, login_as)
    staff = await login_as(d.staff)

    reopened = await set_status(officer, issue["id"], "under_review", "Fix did not hold")

    assert reopened.status_code == 200
    assert reopened.json()["current_assignee"] is None
    assert (await staff.get(f"{API}/issues/{issue['id']}")).status_code == 404
    assert (await set_status(officer, issue["id"], "approved")).status_code == 200
    again = await officer.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(d.staff.id)}
    )
    assert again.status_code == 201, again.text
    assert again.json()["status"] == "assigned"


async def test_reopening_requires_reason(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue, _ = await _resolved_issue(d, login_as)
    teacher = await login_as(d.teacher)

    response = await set_status(teacher, issue["id"], "under_review")

    assert response.status_code == 422


async def test_assignee_and_other_teachers_cannot_reopen(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, _ = await _resolved_issue(d, login_as)
    staff = await login_as(d.staff)
    other_teacher = await login_as(d.teacher2)

    assert (await set_status(staff, issue["id"], "under_review", "x")).status_code == 403
    assert (await set_status(other_teacher, issue["id"], "under_review", "x")).status_code == 404


async def test_reporter_sees_reopen_as_allowed_transition(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, _ = await _resolved_issue(d, login_as)
    teacher = await login_as(d.teacher)

    detail = (await teacher.get(f"{API}/issues/{issue['id']}")).json()

    assert detail["permissions"]["allowed_transitions"] == ["under_review"]
