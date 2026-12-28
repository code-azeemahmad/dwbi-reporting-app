"""Supporting PDF documents on financial issues (owner decision 2026-12-07)."""

import asyncio

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import LoginAs
from tests.issue_helpers import (
    API,
    PNG_BYTES,
    Dept,
    create_issue,
    issue_payload,
    make_dept,
    set_status,
    upload,
)

PDF_BYTES = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n%%EOF\n"


async def _financial_issue(d: Dept, client: AsyncClient) -> dict:
    return await create_issue(
        client,
        d,
        category_id=str(d.financial.id),
        estimated_cost="1500.00",
        requested_budget="2000.00",
        justification="Replace all lab chairs",
    )


async def _add(
    client: AsyncClient,
    issue_id: str,
    data: bytes = PDF_BYTES,
    ctype: str = "application/pdf",
    name: str = "quotation.pdf",
):
    return await client.post(
        f"{API}/issues/{issue_id}/documents", files={"file": (name, data, ctype)}
    )


async def test_reporter_attaches_pdf_to_financial_issue(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await _financial_issue(d, teacher)

    response = await _add(teacher, issue["id"], name="../../Quote #1.pdf")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["original_filename"] == "Quote _1.pdf"
    assert body["content_type"] == "application/pdf"
    assert body["file_size"] == len(PDF_BYTES)
    assert "object_key" not in body
    listed = (await teacher.get(f"{API}/issues/{issue['id']}/documents")).json()
    assert [doc["id"] for doc in listed] == [body["id"]]
    assert listed[0]["url"].startswith("/api/v1/files/")


async def test_document_link_downloads_as_attachment(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await _financial_issue(d, teacher)
    await _add(teacher, issue["id"])
    [doc] = (await teacher.get(f"{API}/issues/{issue['id']}/documents")).json()

    served = await teacher.get(doc["url"])

    assert served.status_code == 200
    assert served.content == PDF_BYTES
    assert served.headers["content-type"] == "application/pdf"
    assert served.headers["content-disposition"].startswith("attachment")
    assert "quotation.pdf" in served.headers["content-disposition"]


async def test_documents_only_on_financial_issues(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)

    response = await _add(teacher, issue["id"])

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "documents_not_allowed"


async def test_only_real_pdfs_are_accepted(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await _financial_issue(d, teacher)

    disguised = await _add(teacher, issue["id"], PNG_BYTES, "application/pdf")
    mislabeled = await _add(teacher, issue["id"], PDF_BYTES, "image/png")
    empty = await _add(teacher, issue["id"], b"", "application/pdf")

    assert disguised.status_code == 422
    assert disguised.json()["error"]["code"] == "bad_type"
    assert mislabeled.status_code == 422
    assert empty.status_code == 422


async def test_document_size_limit(db: AsyncSession, login_as: LoginAs, app) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await _financial_issue(d, teacher)
    too_big = PDF_BYTES + b"\x00" * app.state.settings.upload_max_bytes

    response = await _add(teacher, issue["id"], too_big)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "file_too_large"


async def test_photos_and_documents_share_a_limit_of_three(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    photo = (await upload(teacher)).json()["id"]
    issue = await create_issue(teacher, d, category_id=str(d.financial.id), upload_ids=[photo])
    assert issue["remaining_files"] == 2
    for _ in range(2):
        assert (await _add(teacher, issue["id"])).status_code == 201

    fourth_document = await _add(teacher, issue["id"])
    extra = (await upload(teacher)).json()["id"]
    fourth_photo = await teacher.post(
        f"{API}/issues/{issue['id']}/images", json={"upload_ids": [extra]}
    )

    assert fourth_document.status_code == 422
    assert fourth_document.json()["error"]["code"] == "too_many_files"
    assert fourth_photo.status_code == 422
    assert fourth_photo.json()["error"]["message"] == "An issue can have at most 3 files"
    detail = (await teacher.get(f"{API}/issues/{issue['id']}")).json()
    assert detail["remaining_files"] == 0


async def test_a_photo_and_a_document_cannot_both_take_the_last_place(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    photos = [(await upload(teacher)).json()["id"] for _ in range(3)]
    issue = await create_issue(teacher, d, category_id=str(d.financial.id), upload_ids=photos[:2])

    responses = await asyncio.gather(
        teacher.post(f"{API}/issues/{issue['id']}/images", json={"upload_ids": photos[2:]}),
        _add(teacher, issue["id"]),
    )

    assert sorted(r.status_code for r in responses) == [201, 422]
    detail = (await teacher.get(f"{API}/issues/{issue['id']}")).json()
    assert detail["remaining_files"] == 0


async def test_an_issue_cannot_be_reported_with_four_files(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    ids = [(await upload(teacher)).json()["id"] for _ in range(4)]

    refused = await teacher.post(f"{API}/issues", json=issue_payload(d, upload_ids=ids))
    accepted = await teacher.post(f"{API}/issues", json=issue_payload(d, upload_ids=ids[:3]))

    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "too_many_files"
    assert accepted.status_code == 201


async def test_other_teacher_cannot_see_or_add_documents(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    other = await login_as(d.teacher2)
    issue = await _financial_issue(d, teacher)
    await _add(teacher, issue["id"])

    assert (await other.get(f"{API}/issues/{issue['id']}/documents")).status_code == 404
    assert (await _add(other, issue["id"])).status_code == 404


async def test_reporter_cannot_add_after_review(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await _financial_issue(d, teacher)
    assert (await set_status(chairman, issue["id"], "under_review")).status_code == 200
    assert (await set_status(chairman, issue["id"], "approved")).status_code == 200

    reporter_add = await _add(teacher, issue["id"])
    manager_add = await _add(chairman, issue["id"])

    assert reporter_add.status_code == 403
    assert manager_add.status_code == 201


async def test_delete_rules(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await _financial_issue(d, teacher)
    first = (await _add(teacher, issue["id"])).json()
    second = (await _add(teacher, issue["id"])).json()
    url = f"{API}/issues/{issue['id']}/documents"

    assert (await teacher.delete(f"{url}/{first['id']}")).status_code == 204
    assert (await set_status(chairman, issue["id"], "under_review")).status_code == 200
    assert (await teacher.delete(f"{url}/{second['id']}")).status_code == 403
    assert (await chairman.delete(f"{url}/{second['id']}")).status_code == 204
    assert (await teacher.get(url)).json() == []
