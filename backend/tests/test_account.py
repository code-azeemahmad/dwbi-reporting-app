"""Password reset/change and session management (ADR-012)."""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import SlidingWindowRateLimiter
from app.models import PasswordResetCode, RefreshToken
from app.services import email_service
from tests.conftest import TEST_JWT_SECRET, ClientFactory, LoginAs
from tests.factories import DEFAULT_PASSWORD, make_user
from tests.test_email import FakeMailer, mailer  # noqa: F401 - fixture
from tests.test_signup import last_code, sent_codes

API = "/api/v1"
NEW_PASSWORD = "another-long-passphrase"  # noqa: S105


async def sign_in(client: AsyncClient, email: str, password: str = DEFAULT_PASSWORD) -> int:
    response = await client.post(f"{API}/auth/login", json={"email": email, "password": password})
    return response.status_code


# --- Forgot password ------------------------------------------------------------------


async def test_reset_with_emailed_code_changes_password_and_ends_every_session(
    db: AsyncSession,
    anon: AsyncClient,
    login_as: LoginAs,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    user = await make_user(db)
    signed_in = await login_as(user)

    asked = await anon.post(f"{API}/auth/password/forgot", json={"email": user.email.upper()})
    assert asked.status_code == 202
    code = await last_code(mailer)

    reset = await anon.post(
        f"{API}/auth/password/reset",
        json={"email": user.email, "code": code, "new_password": NEW_PASSWORD},
    )

    assert reset.status_code == 204
    assert (await signed_in.get(f"{API}/auth/me")).status_code == 401
    assert await sign_in(anon, user.email) == 401
    assert await sign_in(anon, user.email, NEW_PASSWORD) == 200
    assert (await db.scalars(select(PasswordResetCode))).all() == []
    await email_service.drain()
    assert "was changed" in mailer.sent[-1].subject


async def test_forgot_for_unknown_or_deactivated_email_looks_the_same_and_sends_nothing(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    inactive = await make_user(db, is_active=False)

    unknown = await anon.post(f"{API}/auth/password/forgot", json={"email": "who@example.edu"})
    deactivated = await anon.post(f"{API}/auth/password/forgot", json={"email": inactive.email})

    assert unknown.status_code == deactivated.status_code == 202
    assert unknown.json().keys() == deactivated.json().keys()
    await email_service.drain()
    assert mailer.sent == []


async def test_repeat_forgot_within_cooldown_sends_no_second_code(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    user = await make_user(db)

    first = await anon.post(f"{API}/auth/password/forgot", json={"email": user.email})
    second = await anon.post(f"{API}/auth/password/forgot", json={"email": user.email})

    assert first.status_code == second.status_code == 202
    assert len(await sent_codes(mailer)) == 1


async def test_reset_with_wrong_code_fails_and_attempts_run_out(
    db: AsyncSession,
    anon: AsyncClient,
    app: FastAPI,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    user = await make_user(db)
    await anon.post(f"{API}/auth/password/forgot", json={"email": user.email})
    code = await last_code(mailer)
    wrong = "000000" if code != "000000" else "111111"
    body = {"email": user.email, "new_password": NEW_PASSWORD}

    for _ in range(app.state.settings.otp_max_attempts):
        bad = await anon.post(f"{API}/auth/password/reset", json=body | {"code": wrong})
        assert bad.json()["error"]["code"] == "invalid_code"
    right = await anon.post(f"{API}/auth/password/reset", json=body | {"code": code})

    assert right.status_code == 422
    assert await sign_in(anon, user.email) == 200


async def test_reset_code_cannot_be_used_for_another_account(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    victim = await make_user(db)
    attacker = await make_user(db)
    await anon.post(f"{API}/auth/password/forgot", json={"email": attacker.email})
    await anon.post(f"{API}/auth/password/forgot", json={"email": victim.email})
    attacker_code = (await sent_codes(mailer))[0]

    response = await anon.post(
        f"{API}/auth/password/reset",
        json={"email": victim.email, "code": attacker_code, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 422
    assert await sign_in(anon, victim.email) == 200


# --- Change password ------------------------------------------------------------------


async def test_change_password_keeps_this_session_and_ends_the_others(
    db: AsyncSession,
    login_as: LoginAs,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    user = await make_user(db)
    here = await login_as(user)
    elsewhere = await login_as(user)

    response = await here.post(
        f"{API}/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 204
    assert (await here.get(f"{API}/auth/me")).status_code == 200
    assert (await elsewhere.get(f"{API}/auth/me")).status_code == 401
    assert await sign_in(anon, user.email, NEW_PASSWORD) == 200
    await email_service.drain()
    assert mailer.sent[-1].to == user.email


async def test_change_password_with_wrong_current_password_keeps_the_session(
    db: AsyncSession, login_as: LoginAs
) -> None:
    user = await make_user(db)
    client = await login_as(user)

    response = await client.post(
        f"{API}/auth/password/change",
        json={"current_password": "not-my-password", "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_current_password"
    assert (await client.get(f"{API}/auth/me")).status_code == 200


async def test_change_password_rejects_reusing_the_current_password(
    db: AsyncSession, login_as: LoginAs
) -> None:
    client = await login_as(await make_user(db))

    response = await client.post(
        f"{API}/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "new_password": DEFAULT_PASSWORD},
    )

    assert response.json()["error"]["code"] == "password_unchanged"


async def test_successful_password_changes_do_not_count_towards_the_limit(
    db: AsyncSession, login_as: LoginAs, app: FastAPI
) -> None:
    client = await login_as(await make_user(db))
    # One failed guess allowed: a successful change must not use it up.
    app.state.account_login_limiter = SlidingWindowRateLimiter(1, 900)

    first = await client.post(
        f"{API}/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )
    second = await client.post(
        f"{API}/auth/password/change",
        json={"current_password": NEW_PASSWORD, "new_password": DEFAULT_PASSWORD},
    )

    assert first.status_code == 204
    assert second.status_code == 204


async def test_change_password_requires_sign_in(anon: AsyncClient, db: AsyncSession) -> None:
    response = await anon.post(
        f"{API}/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 401


# --- Sessions -------------------------------------------------------------------------


async def test_sessions_list_shows_each_device_and_marks_the_current_one(
    db: AsyncSession, make_client: ClientFactory
) -> None:
    user = await make_user(db)
    phone = await make_client()
    laptop = await make_client()
    await phone.post(
        f"{API}/auth/login",
        json={"email": user.email, "password": DEFAULT_PASSWORD},
        headers={"User-Agent": "Phone Browser"},
    )
    await laptop.post(
        f"{API}/auth/login",
        json={"email": user.email, "password": DEFAULT_PASSWORD},
        headers={"User-Agent": "Laptop Browser"},
    )

    sessions = (await phone.get(f"{API}/auth/sessions")).json()

    assert len(sessions) == 2
    current = [s for s in sessions if s["current"]]
    assert [s["user_agent"] for s in current] == ["Phone Browser"]
    assert {s["user_agent"] for s in sessions} == {"Phone Browser", "Laptop Browser"}


async def test_signing_out_another_session_takes_effect_immediately(
    db: AsyncSession, login_as: LoginAs
) -> None:
    user = await make_user(db)
    here = await login_as(user)
    other = await login_as(user)
    [target] = [s for s in (await here.get(f"{API}/auth/sessions")).json() if not s["current"]]

    response = await here.delete(f"{API}/auth/sessions/{target['id']}")

    assert response.status_code == 204
    # The other device's access token has not expired, but its session is gone.
    assert (await other.get(f"{API}/auth/me")).status_code == 401
    assert (await other.post(f"{API}/auth/refresh")).status_code == 401
    assert (await here.get(f"{API}/auth/me")).status_code == 200


async def test_sign_out_other_sessions_keeps_only_this_one(
    db: AsyncSession, login_as: LoginAs
) -> None:
    user = await make_user(db)
    here = await login_as(user)
    others = [await login_as(user), await login_as(user)]

    response = await here.post(f"{API}/auth/sessions/revoke-others")

    assert response.status_code == 204
    for client in others:
        assert (await client.get(f"{API}/auth/me")).status_code == 401
    sessions = (await here.get(f"{API}/auth/sessions")).json()
    assert [s["current"] for s in sessions] == [True]


async def test_cannot_sign_out_another_users_session(db: AsyncSession, login_as: LoginAs) -> None:
    alice = await login_as(await make_user(db))
    bob = await login_as(await make_user(db))
    [bobs] = (await bob.get(f"{API}/auth/sessions")).json()

    response = await alice.delete(f"{API}/auth/sessions/{bobs['id']}")

    assert response.status_code == 404
    assert (await bob.get(f"{API}/auth/me")).status_code == 200


async def test_signing_out_the_current_session_clears_cookies(
    db: AsyncSession, login_as: LoginAs
) -> None:
    client = await login_as(await make_user(db))
    [mine] = (await client.get(f"{API}/auth/sessions")).json()

    response = await client.delete(f"{API}/auth/sessions/{mine['id']}")

    assert response.status_code == 204
    assert any(c.startswith("access_token=") for c in response.headers.get_list("set-cookie"))
    assert (await client.get(f"{API}/auth/me")).status_code == 401


async def test_logout_invalidates_the_access_token_immediately(
    db: AsyncSession, login_as: LoginAs
) -> None:
    client = await login_as(await make_user(db))
    token = client.cookies["access_token"]

    await client.post(f"{API}/auth/logout")

    response = await client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_access_token_without_session_id_is_rejected(
    db: AsyncSession, anon: AsyncClient
) -> None:
    user = await make_user(db)
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": str(user.id), "type": "access", "iat": now, "exp": now + timedelta(minutes=5)},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )

    response = await anon.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_idle_session_cannot_be_refreshed(db: AsyncSession, login_as: LoginAs) -> None:
    client = await login_as(await make_user(db))
    await db.execute(
        update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    await db.commit()

    assert (await client.post(f"{API}/auth/refresh")).status_code == 401
    assert (await client.get(f"{API}/auth/me")).status_code == 401


async def test_refresh_never_extends_a_session_past_its_absolute_lifetime(
    db: AsyncSession, login_as: LoginAs, app: FastAPI
) -> None:
    ttl = timedelta(days=app.state.settings.refresh_token_ttl_days)
    started = datetime.now(UTC) - ttl + timedelta(hours=1)
    client = await login_as(await make_user(db))
    await db.execute(update(RefreshToken).values(session_started_at=started))
    await db.commit()

    assert (await client.post(f"{API}/auth/refresh")).status_code == 204

    db.expire_all()
    live = await db.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_(None)))
    assert live is not None
    assert live.expires_at <= started + ttl + timedelta(seconds=1)
    assert live.session_started_at == started


async def test_refresh_slides_the_idle_timeout(
    db: AsyncSession, login_as: LoginAs, app: FastAPI
) -> None:
    client = await login_as(await make_user(db))
    idle = timedelta(hours=app.state.settings.session_idle_timeout_hours)

    await client.post(f"{API}/auth/refresh")

    live = await db.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_(None)))
    assert live is not None
    assert abs(live.expires_at - (datetime.now(UTC) + idle)) < timedelta(minutes=1)
