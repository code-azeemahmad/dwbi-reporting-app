from httpx import AsyncClient


async def test_liveness_returns_ok_without_database(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness_returns_503_when_database_unreachable(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unreachable"}


async def test_readiness_returns_ok_when_database_reachable(anon: AsyncClient) -> None:
    response = await anon.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_cors_allows_configured_origin(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})

    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


async def test_cors_rejects_unconfigured_origin(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://evil.example"})

    assert "access-control-allow-origin" not in response.headers


async def test_unknown_route_returns_error_envelope(client: AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_state_changing_request_from_foreign_origin_rejected(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/logout", headers={"Origin": "http://evil.example"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_not_allowed"


async def test_database_outage_on_a_normal_endpoint_is_a_clean_503(client: AsyncClient) -> None:
    """A remote database that times out or refuses must not surface as a 500.

    Regression: a Supabase pooler connect timeout escaped as a raw TimeoutError, returned
    500 and made uvicorn drop the keep-alive connection.
    """
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "someone@example.edu", "password": "irrelevant-password"},
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "database_unavailable"
    # Never echo connection details (host, user, password) back to the client.
    assert "127.0.0.1" not in response.text and "nobody" not in response.text
