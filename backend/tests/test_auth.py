from httpx import AsyncClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import DEFAULT_PASSWORD, make_location, make_user

API = "/api/v1"


async def test_login_sets_httponly_cookies_and_returns_profile(
    db: AsyncSession, anon: AsyncClient
) -> None:
    loc = await make_location(db)
    user = await make_user(db, (RoleName.TEACHER, loc.department.id))

    response = await anon.post(
        f"{API}/auth/login", json={"email": user.email.upper(), "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == user.email
    assert body["roles"] == [
        {
            "role": "teacher",
            "department_id": str(loc.department.id),
            "department_name": loc.department.name,
        }
    ]
    cookies = response.headers.get_list("set-cookie")
    assert any(c.startswith("access_token=") and "HttpOnly" in c for c in cookies)
    assert any(c.startswith("refresh_token=") and "Path=/api/v1/auth" in c for c in cookies)
    assert "access_token" not in body


async def test_login_with_wrong_password_rejected(db: AsyncSession, anon: AsyncClient) -> None:
    user = await make_user(db)

    response = await anon.post(f"{API}/auth/login", json={"email": user.email, "password": "nope"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


async def test_login_unknown_email_gives_same_error(anon: AsyncClient, db: AsyncSession) -> None:
    response = await anon.post(
        f"{API}/auth/login", json={"email": "ghost@example.edu", "password": "whatever"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password"


async def test_deactivated_user_cannot_login(db: AsyncSession, anon: AsyncClient) -> None:
    user = await make_user(db, is_active=False)

    response = await anon.post(
        f"{API}/auth/login", json={"email": user.email, "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 401


async def test_login_is_rate_limited(db: AsyncSession, anon: AsyncClient) -> None:
    user = await make_user(db)
    for _ in range(5):
        await anon.post(f"{API}/auth/login", json={"email": user.email, "password": "bad"})

    response = await anon.post(
        f"{API}/auth/login", json={"email": user.email, "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 429


async def test_me_requires_authentication(anon: AsyncClient) -> None:
    response = await anon.get(f"{API}/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_me_rejects_forged_token(anon: AsyncClient) -> None:
    response = await anon.get(f"{API}/auth/me", headers={"Authorization": "Bearer a.b.c"})

    assert response.status_code == 401


async def test_refresh_rotates_and_detects_reuse(
    db: AsyncSession, login_as: LoginAs, make_client
) -> None:
    user = await make_user(db)
    client = await login_as(user)
    old_refresh = client.cookies.get("refresh_token")

    first = await client.post(f"{API}/auth/refresh")
    assert first.status_code == 204
    new_refresh = client.cookies.get("refresh_token")
    assert new_refresh and new_refresh != old_refresh

    # An attacker replays the rotated token: rejected and the whole family is revoked.
    attacker = await make_client()
    attacker.cookies.set("refresh_token", old_refresh)
    replay = await attacker.post(f"{API}/auth/refresh")
    assert replay.status_code == 401

    after = await client.post(f"{API}/auth/refresh")
    assert after.status_code == 401


async def test_logout_revokes_refresh_token(db: AsyncSession, login_as: LoginAs) -> None:
    user = await make_user(db)
    client = await login_as(user)
    refresh_token = client.cookies.get("refresh_token")

    response = await client.post(f"{API}/auth/logout")
    assert response.status_code == 204

    client.cookies.set("refresh_token", refresh_token)
    replay = await client.post(f"{API}/auth/refresh")
    assert replay.status_code == 401


async def test_deactivation_takes_effect_on_existing_session(
    db: AsyncSession, login_as: LoginAs
) -> None:
    admin = await make_user(db, (RoleName.SYSTEM_ADMIN, None))
    user = await make_user(db)
    user_client = await login_as(user)
    admin_client = await login_as(admin)

    response = await admin_client.patch(f"{API}/users/{user.id}/status", json={"is_active": False})
    assert response.status_code == 200

    assert (await user_client.get(f"{API}/auth/me")).status_code == 401
    assert (await user_client.post(f"{API}/auth/refresh")).status_code == 401


async def test_authenticated_request_checks_sign_in_with_one_query(
    db: AsyncSession, login_as: LoginAs
) -> None:
    # Every round-trip to a remote database is felt on every page (ADR-013).
    client = await login_as(await make_user(db, (RoleName.TEACHER, None)))
    statements: list[str] = []

    def record(conn, cursor, statement, *args) -> None:
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        response = await client.get("/api/v1/categories")
    finally:
        event.remove(Engine, "before_cursor_execute", record)

    assert response.status_code == 200
    assert len(statements) == 2  # sign-in check (user, session, roles) + the categories


async def test_logout_with_only_the_access_token_ends_that_session(
    db: AsyncSession, login_as: LoginAs, anon: AsyncClient
) -> None:
    user = await make_user(db)
    client = await login_as(user)
    access_token = client.cookies["access_token"]

    # No cookies at all: only the access token, as a client without the refresh cookie.
    response = await anon.post(
        f"{API}/auth/logout", headers={"Authorization": f"Bearer {access_token}"}
    )

    assert response.status_code == 204
    assert (await client.get(f"{API}/auth/me")).status_code == 401
    assert (await client.post(f"{API}/auth/refresh")).status_code == 401


async def test_logout_with_a_forged_access_token_ends_nothing(
    db: AsyncSession, login_as: LoginAs, anon: AsyncClient
) -> None:
    client = await login_as(await make_user(db))

    response = await anon.post(
        f"{API}/auth/logout", headers={"Authorization": "Bearer not-a-real-token"}
    )

    assert response.status_code == 204
    assert (await client.get(f"{API}/auth/me")).status_code == 200


async def test_api_responses_are_not_cacheable(
    db: AsyncSession, login_as: LoginAs, anon: AsyncClient
) -> None:
    client = await login_as(await make_user(db))

    me = await client.get(f"{API}/auth/me")
    unauthenticated = await anon.get(f"{API}/auth/me")

    assert me.headers["cache-control"] == "no-store"
    assert unauthenticated.headers["cache-control"] == "no-store"
