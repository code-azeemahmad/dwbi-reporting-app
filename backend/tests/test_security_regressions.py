"""Regression tests for findings from the Phase 7 security review."""

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import SlidingWindowRateLimiter
from tests.factories import make_user
from tests.issue_helpers import API


async def test_non_ascii_file_token_is_404_not_500(client) -> None:
    response = await client.get(f"{API}/files/%C3%A9.%C3%A9")

    assert response.status_code == 404


def test_rate_limiter_forgets_idle_keys() -> None:
    limiter = SlidingWindowRateLimiter(max_attempts=3, window_seconds=0)
    for i in range(100):
        limiter.hit(f"k{i}")
        limiter.is_limited(f"k{i}")

    assert len(limiter._hits) == 0  # noqa: SLF001 - verifying internal bookkeeping


async def test_login_is_limited_per_account_across_ips(db: AsyncSession, app) -> None:
    """Rotating source IPs must not give unlimited guesses against one account."""
    user = await make_user(db)
    body = {"email": user.email, "password": "wrong-password"}

    async def attempt(ip: str) -> int:
        transport = ASGITransport(app=app, client=(ip, 1234))
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            return (await c.post(f"{API}/auth/login", json=body)).status_code

    statuses = [await attempt(f"10.0.0.{n}") for n in range(4) for _ in range(5)]
    blocked = await attempt("10.0.0.99")

    assert set(statuses) == {401}
    assert blocked == 429
