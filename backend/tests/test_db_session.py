"""Connection pool behaviour that keeps requests fast against a remote database."""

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
