"""The former known limits: change history, session refresh, upload quota, shared throttling."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import RateLimitedError
from app.models import IssueChange, RateLimitHit, RefreshToken, Upload
from app.services import rate_limit
from app.services.rate_limit import RateLimit
from tests.conftest import LoginAs, running_app
from tests.factories import DEFAULT_PASSWORD, make_category, make_user
from tests.issue_helpers import API, create_issue, make_dept, set_status, upload

# --- Priority and category changes ------------------------------------------------------


async def test_priority_and_category_changes_are_recorded(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    other_category = await make_category(db)
    teacher, chairman = await login_as(d.teacher), await login_as(d.chairman)
    issue = await create_issue(teacher, d, priority="medium")

    response = await chairman.patch(
        f"{API}/issues/{issue['id']}",
        json={"priority": "high", "category_id": str(other_category.id)},
    )

    assert response.status_code == 200, response.text
    changes = (await teacher.get(f"{API}/issues/{issue['id']}/changes")).json()
    assert {(c["field"], c["old_value"], c["new_value"]) for c in changes} == {
        ("priority", "medium", "high"),
        ("category", d.category.name, other_category.name),
    }
    assert {c["changed_by"]["id"] for c in changes} == {str(d.chairman.id)}
    assert all(c["created_at"] for c in changes)


async def test_saving_the_same_value_records_nothing(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d, priority="medium")

    await teacher.patch(
        f"{API}/issues/{issue['id']}",
        json={"priority": "medium", "category_id": str(d.category.id), "title": "New title"},
    )

    assert (await teacher.get(f"{API}/issues/{issue['id']}/changes")).json() == []


async def test_a_refused_change_records_nothing(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher, chairman = await login_as(d.teacher), await login_as(d.chairman)
    issue = await create_issue(teacher, d)
    await set_status(chairman, issue["id"], "under_review")

    response = await teacher.patch(f"{API}/issues/{issue['id']}", json={"priority": "critical"})

    assert response.status_code == 403
    assert await db.scalar(select(func.count()).select_from(IssueChange)) == 0


async def test_changes_are_hidden_from_people_who_cannot_see_the_issue(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d, elsewhere = await make_dept(db), await make_dept(db)
    issue = await create_issue(await login_as(d.teacher), d)

    for user in (d.teacher2, elsewhere.chairman):
        client = await login_as(user)
        assert (await client.get(f"{API}/issues/{issue['id']}/changes")).status_code == 404


# --- Two tabs refreshing at once --------------------------------------------------------


async def test_two_tabs_refreshing_at_once_stay_signed_in(
    db: AsyncSession, login_as: LoginAs, make_client
) -> None:
    client = await login_as(await make_user(db))
    other_tab = await make_client()
    other_tab.cookies.set("refresh_token", client.cookies.get("refresh_token"))

    responses = await asyncio.gather(
        client.post(f"{API}/auth/refresh"), other_tab.post(f"{API}/auth/refresh")
    )

    assert [r.status_code for r in responses] == [204, 204]
    # Only one of them may replace the refresh cookie that both tabs share.
    replaced = [r for r in responses if "refresh_token=" in str(r.headers.get_list("set-cookie"))]
    assert len(replaced) == 1
    assert (await other_tab.get(f"{API}/auth/me")).status_code == 200
    live = select(func.count()).where(RefreshToken.revoked_at.is_(None))
    assert await db.scalar(live) == 1


async def test_a_replay_after_the_grace_period_still_ends_the_session(
    db: AsyncSession, login_as: LoginAs, make_client
) -> None:
    client = await login_as(await make_user(db))
    old = client.cookies.get("refresh_token")
    await client.post(f"{API}/auth/refresh")
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.revoked_at.is_not(None))
        .values(revoked_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    await db.commit()
    attacker = await make_client()
    attacker.cookies.set("refresh_token", old)

    assert (await attacker.post(f"{API}/auth/refresh")).status_code == 401
    assert (await client.get(f"{API}/auth/me")).status_code == 401


async def test_the_grace_period_does_not_revive_a_signed_out_session(
    db: AsyncSession, login_as: LoginAs, make_client
) -> None:
    client = await login_as(await make_user(db))
    old = client.cookies.get("refresh_token")
    await client.post(f"{API}/auth/refresh")
    await client.post(f"{API}/auth/logout")
    late_tab = await make_client()
    late_tab.cookies.set("refresh_token", old)

    assert (await late_tab.post(f"{API}/auth/refresh")).status_code == 401


# --- Waiting uploads --------------------------------------------------------------------


def _stored_pictures(root: str) -> int:
    return len(list(Path(root).rglob("*.png")))


async def test_parallel_uploads_cannot_exceed_the_waiting_limit(
    db: AsyncSession, login_as: LoginAs, app
) -> None:
    client = await login_as(await make_user(db))
    limit = app.state.settings.upload_max_pending_per_user
    for _ in range(limit - 1):
        assert (await upload(client)).status_code == 201

    responses = await asyncio.gather(*(upload(client) for _ in range(5)))

    assert sorted(r.status_code for r in responses) == [201, 409, 409, 409, 409]
    assert await db.scalar(select(func.count()).select_from(Upload)) == limit
    # The refused files are not left behind in storage.
    assert _stored_pictures(app.state.settings.local_storage_root) == limit


# --- Attempts counted across server processes -------------------------------------------


async def test_failed_sign_ins_count_across_server_processes(
    db: AsyncSession, app, test_database_url: str, tmp_path: Path, make_client
) -> None:
    user = await make_user(db)
    client = await make_client()
    for _ in range(5):
        await client.post(f"{API}/auth/login", json={"email": user.email, "password": "bad"})

    from httpx import ASGITransport, AsyncClient

    async with running_app(test_database_url, tmp_path / "second") as second_process:
        transport = ASGITransport(app=second_process)
        async with AsyncClient(transport=transport, base_url="http://test") as other:
            response = await other.post(
                f"{API}/auth/login", json={"email": user.email, "password": DEFAULT_PASSWORD}
            )

    assert response.status_code == 429


async def test_a_successful_sign_in_clears_the_failed_ones(db: AsyncSession, make_client) -> None:
    email = (await make_user(db)).email
    client = await make_client()
    await client.post(f"{API}/auth/login", json={"email": email, "password": "bad"})
    assert await db.scalar(select(func.count()).select_from(RateLimitHit)) == 2
    await db.rollback()

    response = await client.post(
        f"{API}/auth/login", json={"email": email, "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 200
    assert await db.scalar(select(func.count()).select_from(RateLimitHit)) == 0


async def test_parallel_attempts_cannot_exceed_a_limit(app, make_client) -> None:
    client = await make_client()
    app.state.otp_email_limiter = RateLimit("otp-email", max_attempts=2, window_seconds=900)

    responses = await asyncio.gather(
        *(
            client.post(f"{API}/auth/password/forgot", json={"email": "nobody@example.edu"})
            for _ in range(8)
        )
    )

    assert [r.status_code for r in responses].count(429) == 6


async def test_attempts_expire_and_are_removed(db: AsyncSession) -> None:
    limit = RateLimit("test", max_attempts=1, window_seconds=900)
    await rate_limit.record(db, (limit, "someone"))
    await db.execute(text("UPDATE dwbi_project.rate_limit_hits SET expires_at = now()"))
    await db.commit()

    assert await rate_limit.check(db, "Too many", (limit, "someone")) is False
    await rate_limit.record(db, (limit, "someone else"))

    assert await db.scalar(select(func.count()).select_from(RateLimitHit)) == 1


async def test_limits_do_not_share_attempts_and_store_no_addresses(db: AsyncSession) -> None:
    first = RateLimit("first", max_attempts=1, window_seconds=900)
    second = RateLimit("second", max_attempts=1, window_seconds=900)
    await rate_limit.record(db, (first, "teacher@example.edu"))

    assert await rate_limit.check(db, "Too many", (second, "teacher@example.edu")) is False
    try:
        await rate_limit.check(db, "Too many", (first, "teacher@example.edu"))
        raise AssertionError("the first limit should be used up")
    except RateLimitedError:
        pass
    assert "example" not in (await db.scalar(select(RateLimitHit.key_hash)) or "")
