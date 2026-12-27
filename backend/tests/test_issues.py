import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IssueStatusHistory, Notification
from app.models.enums import RoleName
from app.services.issue_service import room_label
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
    assert notified == {d.chairman.id}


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


async def test_rejection_requires_reason(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue = await create_issue(await login_as(d.teacher), d)
    chairman = await login_as(d.chairman)

    missing = await set_status(chairman, issue["id"], "rejected")
    given = await set_status(chairman, issue["id"], "rejected", reason="Not a facility issue")

    assert missing.status_code == 422
    assert given.status_code == 200


async def test_duplicate_links_original(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    original = await create_issue(teacher, d)
    dup = await create_issue(teacher, d)
    chairman = await login_as(d.chairman)

    response = await chairman.patch(
        f"{API}/issues/{dup['id']}/status",
        json={"status": "duplicate", "reason": "Same projector", "duplicate_of_id": original["id"]},
    )

    assert response.status_code == 200
    assert response.json()["duplicate_of"]["issue_number"] == original["issue_number"]


async def test_invalid_transition_rejected(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue = await create_issue(await login_as(d.teacher), d)
    chairman = await login_as(d.chairman)

    response = await set_status(chairman, issue["id"], "closed")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_transition"


async def test_reporter_can_edit_until_review(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    url = f"{API}/issues/{issue['id']}"

    edited = await teacher.patch(url, json={"title": "Projector flickers"})
    await set_status(await login_as(d.chairman), issue["id"], "under_review")
    locked = await teacher.patch(url, json={"title": "Changed again"})

    assert edited.json()["title"] == "Projector flickers"
    assert locked.status_code == 403


async def test_permissions_reflect_role(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    chairman = await login_as(d.chairman)

    as_teacher = (await teacher.get(f"{API}/issues/{issue['id']}")).json()["permissions"]
    as_chairman = (await chairman.get(f"{API}/issues/{issue['id']}")).json()["permissions"]

    assert as_teacher["allowed_transitions"] == []
    assert as_teacher["can_comment_internal"] is False
    assert as_teacher["can_comment"] is True
    assert set(as_chairman["allowed_transitions"]) == {"under_review", "rejected", "duplicate"}


async def test_chairman_takes_an_issue_from_report_to_close(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, chairman = await approved_issue(d, login_as)

    started = await chairman.patch(
        f"{API}/issues/{issue['id']}/status",
        json={"status": "in_progress", "reason": "Electrician: Mr. Aslam"},
    )
    assert started.status_code == 200
    assert (await set_status(chairman, issue["id"], "resolved")).status_code == 200
    closed = await set_status(chairman, issue["id"], "closed")
    assert closed.status_code == 200
    assert closed.json()["closed_at"] is not None

    # The reporter follows every step, including who is doing the work.
    teacher = await login_as(d.teacher)
    history = (await teacher.get(f"{API}/issues/{issue['id']}/history")).json()
    assert [h["new_status"] for h in history] == [
        "submitted",
        "under_review",
        "approved",
        "in_progress",
        "resolved",
        "closed",
    ]
    assert history[3]["reason"] == "Electrician: Mr. Aslam"
    assert all(h["changed_by"]["id"] for h in history)


async def test_chairman_approves_financial_issue(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue = await create_issue(
        await login_as(d.teacher), d, category_id=str(d.financial.id), estimated_cost="100"
    )
    chairman = await login_as(d.chairman)
    await set_status(chairman, issue["id"], "under_review")

    assert (await set_status(chairman, issue["id"], "approved")).status_code == 200


async def test_only_the_chairman_drives_the_workflow(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    admin = await make_user(db, (RoleName.SYSTEM_ADMIN, None))
    issue = await create_issue(await login_as(d.teacher), d)

    for user in (d.teacher, d.teacher2, admin):
        response = await set_status(await login_as(user), issue["id"], "under_review")
        assert response.status_code in (403, 404), user.email


async def test_assigned_is_no_longer_a_status(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    issue, chairman = await approved_issue(d, login_as)

    assert (await set_status(chairman, issue["id"], "assigned")).status_code == 422
    assert (await chairman.get(f"{API}/issues/{issue['id']}/assignments")).status_code == 404


async def test_history_still_shows_the_old_assigned_step(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, chairman = await approved_issue(d, login_as)
    for old, new in (("approved", "assigned"), ("assigned", "in_progress")):
        db.add(
            IssueStatusHistory(
                issue_id=uuid.UUID(issue["id"]),
                changed_by=d.chairman.id,
                old_status=old,
                new_status=new,
            )
        )
    await db.commit()

    response = await chairman.get(f"{API}/issues/{issue['id']}/history")

    assert response.status_code == 200
    assert {"approved", "assigned", "in_progress"} <= {h["new_status"] for h in response.json()}


def test_room_label_does_not_repeat_the_kind_of_room() -> None:
    assert room_label("N4") == "Room N4"
    assert room_label("Lab 1") == "Lab 1"
