import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_user
from tests.issue_helpers import (
    API,
    approved_issue,
    create_issue,
    issue_payload,
    make_dept,
    set_status,
    upload,
)


async def test_teacher_reports_issue_with_images(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    uploads = [(await upload(teacher)).json()["id"] for _ in range(2)]

    issue = await create_issue(teacher, d, upload_ids=uploads)

    assert issue["status"] == "submitted"
    assert re.fullmatch(rf"{d.loc.department.code}-\d{{4}}-00001", issue["issue_number"])
    assert issue["image_count"] == 2
    history = (await teacher.get(f"{API}/issues/{issue['id']}/history")).json()
    assert [(h["old_status"], h["new_status"]) for h in history] == [(None, "submitted")]
    notified = set(
        (
            await db.scalars(
                select(Notification.recipient_id).where(Notification.issue_id == issue["id"])
            )
        ).all()
    )
    assert notified == {d.officer.id, d.chairman.id}


async def test_issue_numbers_are_sequential_per_department(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    first = await create_issue(teacher, d)
    second = await create_issue(teacher, d)

    assert first["issue_number"].endswith("00001")
    assert second["issue_number"].endswith("00002")


async def test_non_financial_issue_requires_building_and_floor(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await teacher.post(
        f"{API}/issues", json=issue_payload(d, building_id=None, floor_id=None, room_id=None)
    )

    assert response.status_code == 422


async def test_department_wide_financial_issue_needs_no_room(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    issue = await create_issue(
        teacher,
        d,
        category_id=str(d.financial.id),
        building_id=None,
        floor_id=None,
        room_id=None,
        estimated_cost="1500.00",
        requested_budget="2000.00",
        justification="Replace all lab chairs",
    )

    assert issue["room"] is None
    assert issue["requested_budget"] == "2000.00"


async def test_financial_fields_rejected_for_normal_category(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await teacher.post(f"{API}/issues", json=issue_payload(d, estimated_cost="10"))

    assert response.status_code == 422


async def test_location_must_be_consistent(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    other = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await teacher.post(
        f"{API}/issues", json=issue_payload(d, room_id=str(other.loc.room.id))
    )

    assert response.status_code == 422


async def test_cannot_report_for_foreign_department(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    other = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await teacher.post(
        f"{API}/issues",
        json=issue_payload(other, category_id=str(d.category.id)),
    )

    assert response.status_code == 403


async def test_full_lifecycle_records_every_transition(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue, officer = await approved_issue(d, login_as)
    staff = await login_as(d.staff)
    chairman = await login_as(d.chairman)

    assigned = await officer.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(d.staff.id)}
    )
    assert assigned.status_code == 201
    assert assigned.json()["status"] == "assigned"
    assert (await set_status(staff, issue["id"], "in_progress")).status_code == 200
    assert (await set_status(staff, issue["id"], "resolved")).status_code == 200
    closed = await set_status(chairman, issue["id"], "closed")
    assert closed.status_code == 200
    assert closed.json()["closed_at"] is not None

    history = (await officer.get(f"{API}/issues/{issue['id']}/history")).json()
    assert [h["new_status"] for h in history] == [
        "submitted",
        "under_review",
        "approved",
        "assigned",
        "in_progress",
        "resolved",
        "closed",
    ]
    assert all(h["changed_by"]["id"] for h in history)
    assignments = (await officer.get(f"{API}/issues/{issue['id']}/assignments")).json()
    assert assignments[0]["completed_at"] is not None


async def test_reassignment_keeps_assignment_history(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    staff2 = await make_user(db, (RoleName.MAINTENANCE_STAFF, d.loc.department.id))
    issue, officer = await approved_issue(d, login_as)
    url = f"{API}/issues/{issue['id']}/assignments"

    await officer.post(url, json={"assigned_to": str(d.staff.id)})
    again = await officer.post(url, json={"assigned_to": str(staff2.id)})

    assert again.json()["current_assignee"]["id"] == str(staff2.id)
    rows = (await officer.get(url)).json()
    assert len(rows) == 2
    assert rows[0]["unassigned_at"] is not None


async def test_cannot_assign_staff_from_another_department(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    other = await make_dept(db)
    issue, officer = await approved_issue(d, login_as)

    response = await officer.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(other.staff.id)}
    )

    assert response.status_code == 422


async def test_rejection_requires_reason(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue = await create_issue(await login_as(d.teacher), d)
    officer = await login_as(d.officer)

    missing = await set_status(officer, issue["id"], "rejected")
    given = await set_status(officer, issue["id"], "rejected", reason="Not a facility issue")

    assert missing.status_code == 422
    assert given.status_code == 200


async def test_duplicate_links_original(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    original = await create_issue(teacher, d)
    dup = await create_issue(teacher, d)
    officer = await login_as(d.officer)

    response = await officer.patch(
        f"{API}/issues/{dup['id']}/status",
        json={"status": "duplicate", "reason": "Same projector", "duplicate_of_id": original["id"]},
    )

    assert response.status_code == 200
    assert response.json()["duplicate_of"]["issue_number"] == original["issue_number"]


async def test_officer_cannot_approve_financial_issue(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(
        teacher, d, category_id=str(d.financial.id), room_id=None, estimated_cost="100"
    )
    officer = await login_as(d.officer)
    chairman = await login_as(d.chairman)
    await set_status(officer, issue["id"], "under_review")

    denied = await set_status(officer, issue["id"], "approved")
    allowed = await set_status(chairman, issue["id"], "approved")

    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "chairman_approval_required"
    assert allowed.status_code == 200


async def test_unauthorized_roles_cannot_drive_workflow(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    admin = await make_user(db, (RoleName.SYSTEM_ADMIN, None))
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)

    for user in (d.teacher, d.staff, admin):
        client = await login_as(user)
        response = await set_status(client, issue["id"], "under_review")
        assert response.status_code in (403, 404), user.email
    assign = await teacher.post(
        f"{API}/issues/{issue['id']}/assignments", json={"assigned_to": str(d.staff.id)}
    )
    assert assign.status_code == 403


async def test_invalid_transition_rejected(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue = await create_issue(await login_as(d.teacher), d)
    officer = await login_as(d.officer)

    response = await set_status(officer, issue["id"], "closed")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_transition"


async def test_reporter_can_edit_until_review(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    url = f"{API}/issues/{issue['id']}"

    edited = await teacher.patch(url, json={"title": "Projector flickers"})
    await set_status(await login_as(d.officer), issue["id"], "under_review")
    locked = await teacher.patch(url, json={"title": "Changed again"})

    assert edited.json()["title"] == "Projector flickers"
    assert locked.status_code == 403


async def test_officer_is_told_chairman_must_approve(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    financial = await create_issue(
        teacher, d, category_id=str(d.financial.id), room_id=None, estimated_cost="100"
    )
    ordinary = await create_issue(teacher, d)
    officer = await login_as(d.officer)
    chairman = await login_as(d.chairman)

    async def flag(client, issue_id: str) -> bool:
        detail = (await client.get(f"{API}/issues/{issue_id}")).json()
        return detail["permissions"]["awaiting_chairman_approval"]

    submitted = await flag(officer, financial["id"])
    await set_status(officer, financial["id"], "under_review")
    await set_status(officer, ordinary["id"], "under_review")
    under_review = {
        "officer": await flag(officer, financial["id"]),
        "chairman": await flag(chairman, financial["id"]),
        "teacher": await flag(teacher, financial["id"]),
        "officer_ordinary": await flag(officer, ordinary["id"]),
    }
    await set_status(chairman, financial["id"], "approved")
    approved = await flag(officer, financial["id"])

    assert submitted is False
    assert under_review == {
        "officer": True,
        "chairman": False,
        "teacher": False,
        "officer_ordinary": False,
    }
    assert approved is False


async def test_permissions_reflect_role(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    officer = await login_as(d.officer)

    as_teacher = (await teacher.get(f"{API}/issues/{issue['id']}")).json()["permissions"]
    as_officer = (await officer.get(f"{API}/issues/{issue['id']}")).json()["permissions"]

    assert as_teacher["allowed_transitions"] == []
    assert as_teacher["can_comment_internal"] is False
    assert as_teacher["can_comment_reporter_visible"] is True
    assert set(as_officer["allowed_transitions"]) == {"under_review", "rejected", "duplicate"}
