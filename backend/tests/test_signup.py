"""Teacher self sign-up with a one-time email code (ADR-012)."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Department, PendingSignup, User
from app.services import email_service
from tests.factories import DEFAULT_PASSWORD, make_location, make_user
from tests.test_email import FakeMailer, mailer  # noqa: F401 - fixture

API = "/api/v1"
DOMAIN = "uni.example.edu"
EMAIL = f"new.teacher@{DOMAIN}"
NEW_PASSWORD = "a-brand-new-passphrase"  # noqa: S105
CODE_RE = re.compile(r"code is: (\d{6})")


async def accepting_department(db: AsyncSession, *domains: str) -> Department:
    loc = await make_location(db)
    loc.department.email_domains = list(domains or (DOMAIN,))
    await db.commit()
    return loc.department


def signup_body(dept: Department, email: str = EMAIL) -> dict:
    return {
        "full_name": "New Teacher",
        "email": email,
        "password": NEW_PASSWORD,
        "department_id": str(dept.id),
    }


async def sent_codes(fake: FakeMailer) -> list[str]:
    await email_service.drain()
    return [m.group(1) for m in (CODE_RE.search(x.body) for x in fake.sent) if m]


async def last_code(fake: FakeMailer) -> str:
    codes = await sent_codes(fake)
    assert codes, "no code was emailed"
    return codes[-1]


async def test_lookup_lists_only_active_departments_accepting_the_domain(
    db: AsyncSession, anon: AsyncClient
) -> None:
    accepting = await accepting_department(db)
    await accepting_department(db, "other.example.edu")
    closed = await accepting_department(db)
    closed.is_active = False
    await db.commit()

    response = await anon.get(
        f"{API}/auth/signup/departments", params={"email": f"Someone@{DOMAIN.upper()}"}
    )

    assert response.status_code == 200
    assert response.json() == [{"id": str(accepting.id), "name": accepting.name}]


async def test_signup_emails_a_code_and_verifying_creates_a_signed_in_teacher(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)

    started = await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    assert started.status_code == 202
    assert started.json()["email"] == EMAIL
    code = await last_code(mailer)
    assert mailer.sent[-1].to == EMAIL
    # No account exists until the email is verified.
    assert await db.scalar(select(User).where(User.email == EMAIL)) is None

    verified = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": code})

    assert verified.status_code == 200, verified.text
    assert verified.json()["roles"] == [
        {"role": "teacher", "department_id": str(dept.id), "department_name": dept.name}
    ]
    assert (await anon.get(f"{API}/auth/me")).status_code == 200
    assert (await db.scalars(select(PendingSignup))).all() == []
    login = await anon.post(f"{API}/auth/login", json={"email": EMAIL, "password": NEW_PASSWORD})
    assert login.status_code == 200


async def test_code_is_stored_only_as_a_hash(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    code = await last_code(mailer)

    pending = await db.scalar(select(PendingSignup))

    assert pending is not None
    assert code not in pending.code_hash
    assert len(pending.code_hash) == 64


@pytest.mark.parametrize("email", [f"x@not-{DOMAIN}", f"x@sub.{DOMAIN}"])
async def test_signup_rejects_email_domains_the_department_does_not_accept(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
    email: str,
) -> None:
    dept = await accepting_department(db)

    response = await anon.post(f"{API}/auth/signup", json=signup_body(dept, email))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "email_domain_not_accepted"
    assert await sent_codes(mailer) == []


async def test_signup_to_an_inactive_department_is_rejected(
    db: AsyncSession, anon: AsyncClient
) -> None:
    dept = await accepting_department(db)
    dept.is_active = False
    await db.commit()

    response = await anon.post(f"{API}/auth/signup", json=signup_body(dept))

    assert response.status_code == 422


async def test_signup_for_an_existing_account_reveals_nothing_and_warns_the_owner(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    owner = await make_user(db, email=f"owner@{DOMAIN}")

    response = await anon.post(f"{API}/auth/signup", json=signup_body(dept, owner.email))

    assert response.status_code == 202
    assert await sent_codes(mailer) == []
    [warning] = mailer.sent
    assert warning.to == owner.email
    assert "already have one" in warning.body
    assert (await db.scalars(select(PendingSignup))).all() == []
    login = await anon.post(
        f"{API}/auth/login", json={"email": owner.email, "password": DEFAULT_PASSWORD}
    )
    assert login.status_code == 200


async def test_unverified_signup_cannot_sign_in(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))

    response = await anon.post(f"{API}/auth/login", json={"email": EMAIL, "password": NEW_PASSWORD})

    assert response.status_code == 401


async def test_wrong_codes_use_up_attempts_then_even_the_right_code_fails(
    db: AsyncSession,
    anon: AsyncClient,
    app: FastAPI,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    code = await last_code(mailer)
    wrong = "000000" if code != "000000" else "111111"

    for _ in range(app.state.settings.otp_max_attempts):
        bad = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": wrong})
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "invalid_code"
    right = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": code})

    assert right.status_code == 422
    assert await db.scalar(select(User).where(User.email == EMAIL)) is None


async def test_expired_code_is_rejected(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    code = await last_code(mailer)
    await db.execute(
        update(PendingSignup).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    await db.commit()

    response = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": code})

    assert response.status_code == 422


async def test_verify_for_an_unknown_email_gives_the_same_error(
    db: AsyncSession, anon: AsyncClient
) -> None:
    response = await anon.post(
        f"{API}/auth/signup/verify", json={"email": f"nobody@{DOMAIN}", "code": "123456"}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_code"


async def test_resend_waits_for_the_cooldown_and_replaces_the_old_code(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    first = await last_code(mailer)

    too_soon = await anon.post(f"{API}/auth/signup/resend", json={"email": EMAIL})
    assert too_soon.status_code == 429
    assert too_soon.json()["error"]["details"]["resend_after_seconds"] > 0

    await db.execute(
        update(PendingSignup).values(last_sent_at=datetime.now(UTC) - timedelta(hours=1))
    )
    await db.commit()
    resent = await anon.post(f"{API}/auth/signup/resend", json={"email": EMAIL})
    assert resent.status_code == 202
    second = await last_code(mailer)

    if first != second:
        old = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": first})
        assert old.status_code == 422
    new = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": second})
    assert new.status_code == 200


async def test_resend_for_an_unknown_email_sends_nothing(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    response = await anon.post(f"{API}/auth/signup/resend", json={"email": f"x@{DOMAIN}"})

    assert response.status_code == 202
    await email_service.drain()
    assert mailer.sent == []


async def test_department_closing_signups_before_verification_blocks_the_account(
    db: AsyncSession,
    anon: AsyncClient,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    await anon.post(f"{API}/auth/signup", json=signup_body(dept))
    code = await last_code(mailer)
    dept.email_domains = []
    await db.commit()

    response = await anon.post(f"{API}/auth/signup/verify", json={"email": EMAIL, "code": code})

    assert response.status_code == 422
    assert await db.scalar(select(User).where(User.email == EMAIL)) is None


async def test_signup_is_refused_in_production_without_email(
    db: AsyncSession, anon: AsyncClient, app: FastAPI
) -> None:
    dept = await accepting_department(db)
    app.state.settings = app.state.settings.model_copy(update={"app_env": "production"})

    response = await anon.post(f"{API}/auth/signup", json=signup_body(dept))

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "email_unavailable"
    assert (await db.scalars(select(PendingSignup))).all() == []


async def test_code_requests_are_rate_limited_per_ip(
    db: AsyncSession,
    anon: AsyncClient,
    app: FastAPI,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    for _ in range(app.state.settings.otp_request_rate_limit):
        await anon.post(f"{API}/auth/password/forgot", json={"email": f"x@{DOMAIN}"})

    response = await anon.post(f"{API}/auth/password/forgot", json={"email": f"x@{DOMAIN}"})

    assert response.status_code == 429


async def test_signup_requires_a_long_enough_password(db: AsyncSession, anon: AsyncClient) -> None:
    dept = await accepting_department(db)

    response = await anon.post(f"{API}/auth/signup", json=signup_body(dept) | {"password": "short"})

    assert response.status_code == 422


async def test_code_emails_are_rate_limited_per_recipient(
    db: AsyncSession,
    make_client,
    app: FastAPI,
    mailer: FakeMailer,  # noqa: F811
) -> None:
    dept = await accepting_department(db)
    owner = await make_user(db, email=f"owner@{DOMAIN}")
    body = signup_body(dept, owner.email)

    for _ in range(app.state.settings.otp_email_rate_limit):
        assert (
            await (await make_client()).post(f"{API}/auth/signup", json=body)
        ).status_code == 202
    blocked = await (await make_client()).post(
        f"{API}/auth/password/forgot", json={"email": owner.email}
    )

    assert blocked.status_code == 429
    await email_service.drain()
    assert len(mailer.sent) == app.state.settings.otp_email_rate_limit
