"""What the analytics tests share: the made-up world and short ways to read answers."""

from dataclasses import dataclass
from datetime import UTC, datetime

from httpx import AsyncClient

from tests.issue_helpers import Dept

API = "/api/v1/analytics"
AS_OF = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)  # a Sunday


@dataclass
class World:
    a: Dept
    b: Dept
    chairman: AsyncClient
    admin: AsyncClient
    plumbing: str
    wiring: str


async def get(client: AsyncClient, path: str, **params: object) -> dict:
    response = await client.get(f"{API}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def rows(report: dict, table: str) -> dict[str, dict]:
    return {r["label"]: r["values"] for r in report["tables"][table]["rows"]}
