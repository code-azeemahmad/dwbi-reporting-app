"""Short videos recorded with the in-app camera (ADR-016): same rules as photos."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Upload
from app.services.upload_service import detect_media_type
from tests.conftest import LoginAs
from tests.issue_helpers import API, create_issue, make_dept, upload


def _mp4(brand: bytes) -> bytes:
    return b"\x00\x00\x00\x20ftyp" + brand + b"\x00\x00\x02\x00isomiso6mp41" + b"\x00" * 64


# EBML header as Chrome writes it: version fields, then DocType (0x4282) "webm".
_EBML = b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04\x42\xf3\x81\x08"
WEBM_BYTES = _EBML + b"\x42\x82\x84webm\x42\x87\x81\x04" + b"\x00" * 64
MATROSKA_BYTES = _EBML + b"\x42\x82\x88matroska\x42\x87\x81\x04" + b"webm" + b"\x00" * 64
MP4_BYTES = _mp4(b"iso5")


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (MP4_BYTES, "video/mp4"),
        (_mp4(b"isom"), "video/mp4"),
        (_mp4(b"mp42"), "video/mp4"),
        (WEBM_BYTES, "video/webm"),
        (_mp4(b"heic"), None),  # an iPhone photo, not a video
        (_mp4(b"avif"), None),
        (_mp4(b"qt  "), None),
        (MATROSKA_BYTES, None),
        (_EBML, None),
        (b"\x00\x00\x00\x20ftyp", None),
        (b"", None),
    ],
)
def test_media_type_comes_from_the_content(data: bytes, expected: str | None) -> None:
    assert detect_media_type(data) == expected


@pytest.mark.parametrize(
    ("data", "declared", "stored"),
    [
        (MP4_BYTES, "video/mp4", "video/mp4"),
        (WEBM_BYTES, "video/webm;codecs=vp8,opus", "video/webm"),
    ],
)
async def test_recorded_video_is_accepted_and_playable_by_the_chairman(
    db: AsyncSession, login_as: LoginAs, data: bytes, declared: str, stored: str
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    uploaded = await upload(teacher, data, declared)

    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["content_type"] == stored
    key = await db.scalar(select(Upload.object_key))
    assert key is not None
    assert key.startswith("videos/")
    issue = await create_issue(teacher, d, upload_ids=[uploaded.json()["id"]])
    chairman = await login_as(d.chairman)
    [video] = (await chairman.get(f"{API}/issues/{issue['id']}/images")).json()
    assert video["content_type"] == stored
    # Players, iPhones above all, ask for the file in pieces.
    part = await chairman.get(video["url"], headers={"Range": "bytes=0-9"})
    assert part.status_code == 206
    assert part.headers["content-type"] == stored
    assert part.content == data[:10]


async def test_other_teachers_cannot_see_a_video(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    upload_id = (await upload(teacher, MP4_BYTES, "video/mp4")).json()["id"]
    issue = await create_issue(teacher, d, upload_ids=[upload_id])

    colleague = await login_as(d.teacher2)

    assert (await colleague.get(f"{API}/issues/{issue['id']}/images")).status_code == 404


@pytest.mark.parametrize(
    ("data", "declared"),
    [
        (_mp4(b"heic"), "video/mp4"),
        (b"<html><script>alert(1)</script></html>", "video/webm"),
        (WEBM_BYTES, "video/mp4"),
        (MP4_BYTES, "image/jpeg"),
    ],
)
async def test_disguised_videos_are_refused(
    db: AsyncSession, login_as: LoginAs, data: bytes, declared: str
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    response = await upload(teacher, data, declared)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "bad_type"


async def test_oversized_video_is_refused(db: AsyncSession, login_as: LoginAs, app) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    too_big = MP4_BYTES + b"\x00" * app.state.settings.upload_max_bytes

    response = await upload(teacher, too_big, "video/mp4")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "file_too_large"
