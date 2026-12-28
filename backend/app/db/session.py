"""Async engine and session factory construction."""

import asyncio
import logging
import time
import uuid

from sqlalchemy import event, make_url
from sqlalchemy.exc import DisconnectionError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.core.config import Settings

logger = logging.getLogger(__name__)

_IDLE_SINCE = "idle_since"
# Supabase's transaction pooler (Supavisor). It lends a server connection for one
# transaction at a time, so nothing may be kept on a connection between transactions.
TRANSACTION_POOLER_PORT = 6543


def _pooler_args(database_url: str) -> dict[str, object]:
    """Turn off statement reuse behind a transaction pooler, where it breaks queries."""
    if make_url(database_url).port != TRANSACTION_POOLER_PORT:
        return {}
    return {
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
        # Unique names: another client may have left a statement on the same connection.
        "prepared_statement_name_func": lambda: f"__asyncpg_{uuid.uuid4()}__",
    }


def build_engine(settings: Settings) -> AsyncEngine:
    engine = create_async_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        # Reuse the most recently used connection: its prepared statements and type
        # lookups are already cached, which saves remote round-trips. Extra connections
        # stay idle for bursts and are health-checked when picked up again.
        pool_use_lifo=True,
        # Replaced by _ping_when_idle: a ping on every checkout costs a full round-trip
        # per request against a remote database.
        pool_pre_ping=False,
        connect_args={
            "timeout": settings.db_connect_timeout_seconds,
            "command_timeout": settings.db_command_timeout_seconds,
            **_pooler_args(settings.database_url),
        },
    )
    _ping_when_idle(engine, settings.db_ping_after_idle_seconds)
    return engine


def _ping_when_idle(engine: AsyncEngine, idle_seconds: float) -> None:
    """Check a pooled connection only when it has been idle; drop it if the server closed it."""

    @event.listens_for(engine.sync_engine, "checkin")
    def _checked_in(dbapi_connection, record) -> None:
        record.info[_IDLE_SINCE] = time.monotonic()

    @event.listens_for(engine.sync_engine, "checkout")
    def _checked_out(dbapi_connection, record, proxy) -> None:
        idle_since = record.info.get(_IDLE_SINCE)
        if idle_since is None or time.monotonic() - idle_since < idle_seconds:
            return  # brand-new or recently used
        try:
            engine.dialect.do_ping(dbapi_connection)
        except Exception as exc:
            # The pool discards this connection and retries with a fresh one.
            raise DisconnectionError("stale pooled connection") from exc


async def warm_pool(engine: AsyncEngine, count: int) -> int:
    """Open up to `count` connections now and return them to the pool; returns how many opened."""
    connections = await asyncio.gather(
        *(engine.connect() for _ in range(count)), return_exceptions=True
    )
    opened = 0
    for conn in connections:
        if isinstance(conn, BaseException):
            logger.warning("database pool warm-up: %s", type(conn).__name__)
            continue
        await conn.close()
        opened += 1
    return opened


def build_sessionmaker(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)
