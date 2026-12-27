from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Upload
from tests.conftest import LoginAs
from tests.issue_helpers import API, JPEG_BYTES, PNG_BYTES, create_issue, make_dept, upload


async def test_upload_rejects_non_image_content(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await upload(teacher, b"<html>not an image</html>", "image/png")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "bad_type"


async def test_upload_rejects_mismatched_declared_type(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await upload(teacher, JPEG_BYTES, "image/png")

    assert response.status_code == 422


async def test_upload_rejects_oversized_file(db: AsyncSession, login_as: LoginAs, app) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    too_big = PNG_BYTES + b"\x00" * app.state.settings.upload_max_bytes

    response = await upload(teacher, too_big)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "file_too_large"


async def test_upload_response_exposes_no_object_key(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    body = (await upload(teacher)).json()

    assert "object_key" not in body
    assert body["preview_url"].startswith("/api/v1/files/")


async def test_cannot_attach_another_users_upload(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    owner = await login_as(d.teacher)
    thief = await login_as(d.teacher2)
    upload_id = (await upload(owner)).json()["id"]

    response = await thief.post(
        f"{API}/issues",
        json={
            "department_id": str(d.loc.department.id),
            "building_id": str(d.loc.building.id),
            "floor_id": str(d.loc.floor.id),
            "category_id": str(d.category.id),
            "title": "Steal",
            "description": "x",
            "upload_ids": [upload_id],
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_uploads"
    # The failed submission left no issue behind (atomic).
    assert (await thief.get(f"{API}/issues")).json()["total"] == 0


async def test_expired_upload_cannot_be_attached(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    upload_id = (await upload(teacher)).json()["id"]
    await db.execute(update(Upload).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    await db.commit()

    response = await teacher.post(
        f"{API}/issues",
        json={
            "department_id": str(d.loc.department.id),
            "building_id": str(d.loc.building.id),
            "floor_id": str(d.loc.floor.id),
            "category_id": str(d.category.id),
            "title": "Late",
            "description": "x",
            "upload_ids": [upload_id],
        },
    )

    assert response.status_code == 422


async def test_client_cannot_supply_object_key(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await teacher.post(
        f"{API}/issues/00000000-0000-0000-0000-000000000000/images",
        json={"upload_ids": [], "object_key": "images/evil.png"},
    )

    assert response.status_code == 422


async def test_signed_image_url_serves_file_and_rejects_tampering(
    db: AsyncSession, login_as: LoginAs, anon
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    upload_id = (await upload(teacher)).json()["id"]
    issue = await create_issue(teacher, d, upload_ids=[upload_id])

    images = (await teacher.get(f"{API}/issues/{issue['id']}/images")).json()
    url = images[0]["url"]
    served = await anon.get(url)
    tampered = await anon.get(url[:-3] + "AAA")

    assert served.status_code == 200
    assert served.content == PNG_BYTES
    assert served.headers["content-type"] == "image/png"
    assert served.headers["x-content-type-options"] == "nosniff"
    assert tampered.status_code == 404


async def test_reporter_sees_only_reporter_visible_comments(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    chairman = await login_as(d.chairman)
    url = f"{API}/issues/{issue['id']}/comments"

    await chairman.post(url, json={"content": "Budget concern", "visibility": "internal"})
    await chairman.post(url, json={"content": "We are on it", "visibility": "reporter_visible"})

    teacher_view = [c["content"] for c in (await teacher.get(url)).json()]
    chairman_view = [c["content"] for c in (await chairman.get(url)).json()]
    assert teacher_view == ["We are on it"]
    assert chairman_view == ["Budget concern", "We are on it"]


async def test_teacher_cannot_post_internal_comment(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)

    response = await teacher.post(
        f"{API}/issues/{issue['id']}/comments",
        json={"content": "secret", "visibility": "internal"},
    )

    assert response.status_code == 403


async def test_reporter_notified_of_visible_comment_but_not_internal(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)
    chairman = await login_as(d.chairman)
    url = f"{API}/issues/{issue['id']}/comments"

    await chairman.post(url, json={"content": "internal", "visibility": "internal"})
    assert (await teacher.get(f"{API}/notifications/unread-count")).json()["unread"] == 0
    await chairman.post(url, json={"content": "visible", "visibility": "reporter_visible"})
    assert (await teacher.get(f"{API}/notifications/unread-count")).json()["unread"] == 1


async def test_notifications_are_private_and_markable(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    await create_issue(teacher, d)
    chairman = await login_as(d.chairman)
    notes = (await chairman.get(f"{API}/notifications")).json()
    note_id = notes["items"][0]["id"]

    stolen = await teacher.patch(f"{API}/notifications/{note_id}/read")
    own = await chairman.patch(f"{API}/notifications/{note_id}/read")

    assert stolen.status_code == 404
    assert own.status_code == 204
    assert (await chairman.get(f"{API}/notifications/unread-count")).json()["unread"] == 0


async def test_lost_photo_is_listed_as_unavailable_without_hiding_the_others(
    db: AsyncSession, login_as: LoginAs, app, monkeypatch
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    upload_ids = [(await upload(teacher)).json()["id"] for _ in range(2)]
    issue = await create_issue(teacher, d, upload_ids=upload_ids)
    storage = app.state.storage
    sign = storage.signed_urls

    async def first_object_lost(objects):
        urls = await sign(objects)
        return [None, *urls[1:]]

    monkeypatch.setattr(storage, "signed_urls", first_object_lost)

    response = await teacher.get(f"{API}/issues/{issue['id']}/images")

    assert response.status_code == 200
    images = response.json()
    assert len(images) == 2
    assert images[0]["url"] is None
    assert images[1]["url"].startswith("/api/v1/files/")
