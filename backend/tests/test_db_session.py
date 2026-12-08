"""Connection pool behaviour that keeps requests fast against a remote database."""

import pytest
from sqlalchemy import text

from app.db.session import build_engine, warm_pool
from tests.conftest import make_settings


async def _use_twice(engine) -> None:
    for _ in range(2):
        async with engine.connect() as conn:
            await conn.execute(text("select 1"))


async def test_recently_used_connection_is_not_pinged(test_database_url, monkeypatch) -> None:
    engine = build_engine(
        make_settings(database_url=test_database_url, db_ping_after_idle_seconds=3600)
    )
    pings: list[object] = []
    monkeypatch.setattr(engine.dialect, "do_ping", lambda conn: pings.append(conn) or True)
    try:
        await _use_twice(engine)
    finally:
        await engine.dispose()

    assert pings == []


async def test_connection_idle_past_threshold_is_pinged(test_database_url, monkeypatch) -> None:
    engine = build_engine(
        make_settings(database_url=test_database_url, db_ping_after_idle_seconds=0)
    )
    pings: list[object] = []
    monkeypatch.setattr(engine.dialect, "do_ping", lambda conn: pings.append(conn) or True)
    try:
        await _use_twice(engine)
    finally:
        await engine.dispose()

    assert len(pings) == 1  # the reused connection; a brand-new one needs no check


async def test_warm_pool_opens_connections_up_front(test_database_url) -> None:
    engine = build_engine(make_settings(database_url=test_database_url, db_pool_size=3))
    try:
        opened = await warm_pool(engine, 3)
        idle_in_pool = engine.pool.checkedin()
    finally:
        await engine.dispose()

    assert opened == 3
    assert idle_in_pool == 3


async def test_query_without_a_reply_in_time_fails_instead_of_hanging(test_database_url) -> None:
    # A dropped network path otherwise leaves a request (or start-up) waiting forever.
    engine = build_engine(
        make_settings(database_url=test_database_url, db_command_timeout_seconds=1)
    )
    try:
        async with engine.connect() as conn:
            with pytest.raises(Exception) as caught:
                await conn.execute(text("select pg_sleep(2)"))
    finally:
        await engine.dispose()

    assert (
        "timeout" in type(caught.value).__name__.lower() or "timeout" in repr(caught.value).lower()
    )
