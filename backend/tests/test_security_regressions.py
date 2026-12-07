"""Regression tests for findings from the Phase 7 security review."""

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_user
from tests.issue_helpers import API, approved_issue, create_issue, make_dept, set_status


async def _under_review(d, login_as: LoginAs, **overrides) -> tuple[dict, object]:
    issue = await create_issue(await login_as(d.teacher), d, **overrides)
    officer = await login_as(d.officer)
    assert (await set_status(officer, issue["id"], "under_review")).status_code == 200
    return issue, officer


async def test_officer_cannot_lower_critical_priority_to_skip_chairman(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await _under_review(d, login_as, priority="critical")

    response = await officer.patch(f"{API}/issues/{issue['id']}", json={"priority": "high"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "chairman_approval_required"
    assert (await set_status(officer, issue["id"], "approved")).status_code == 403


async def test_officer_cannot_move_financial_issue_to_plain_category(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await _under_review(d, login_as, category_id=str(d.financial.id))

    response = await officer.patch(
        f"{API}/issues/{issue['id']}", json={"category_id": str(d.category.id)}
    )

    assert response.status_code == 403


async def test_officer_may_still_raise_priority_and_chairman_may_lower_it(
    db: AsyncSession, login_as: LoginAs
) -> None:
    d = await make_dept(db)
    issue, officer = await _under_review(d, login_as, priority="high")
    raised = await officer.patch(f"{API}/issues/{issue['id']}", json={"priority": "critical"})
    chairman = await login_as(d.chairman)
    lowered = await chairman.patch(f"{API}/issues/{issue['id']}", json={"priority": "high"})

    assert raised.status_code == 200
    assert lowered.status_code == 200


async def test_reassigned_staff_lose_access(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    second = await make_user(db, (RoleName.MAINTENANCE_STAFF, d.loc.department.id))
    issue, officer = await approved_issue(d, login_as)
    url = f"{API}/issues/{issue['id']}"
    for staff in (d.staff, second):
        r = await officer.post(f"{url}/assignments", json={"assigned_to": str(staff.id)})
        assert r.status_code == 201, r.text
    former = await login_as(d.staff)

    for suffix in ("", "/images", "/comments", "/history"):
        assert (await former.get(url + suffix)).status_code == 404, suffix
    comment = await former.post(f"{url}/comments", json={"content": "x", "visibility": "internal"})
    assert comment.status_code == 404
    assert (await former.get(f"{API}/issues")).json()["total"] == 0
    assert (await (await login_as(second)).get(url)).status_code == 200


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
