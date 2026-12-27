"""Read-only access to the data warehouse, limited to one department where required.

The warehouse is optional: when it is missing or being rebuilt only analytics is affected.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import asyncpg
from sqlalchemy import exc, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

POOL_SIZE = 4
CONNECT_TIMEOUT_SECONDS = 5
COMMAND_TIMEOUT_SECONDS = 20  # the login itself is limited to 15 s per statement
POOL_WAIT_SECONDS = 10
# Row-level security hides from the planner how many rows a query will see: it expects one
# and picks nested loops, comparing every pair of rows (20 times slower on real data).
# Hash joins are the right choice for a star schema at any size.
PLANNER_SETTINGS = {"enable_nestloop": "off"}
# The tables are replaced as a whole after each pipeline run; a query that meets the swap
# fails with one of these and works when tried again.
SWAPPED = {"42P01", "3F000", "XX000", "0A000"}
# Classes: connection, sign-in, missing database, resources, cancelled, shutting down, locks.
UNAVAILABLE_CLASSES = ("08", "28", "3D", "53", "57", "55")
_CONNECT_ERRORS = (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError)

_SET_SCOPE = text(
    "SELECT set_config('app.scope', :scope, true),"
    " set_config('app.department_id', :department_id, true)"
)


class AnalyticsUnavailableError(ServiceUnavailableError):
    code = "analytics_unavailable"

    def __init__(self) -> None:
        super().__init__(
            "Analytics is not available right now. The rest of the app is not affected."
        )


@dataclass(frozen=True)
class Scope:
    """Whose rows a query may see: one department's, or the whole university's (None)."""

    department_id: str | None


class Warehouse:
    def __init__(self, url: str | None) -> None:
        self._engine = (
            create_async_engine(
                url,
                pool_size=POOL_SIZE,
                max_overflow=POOL_SIZE,
                pool_timeout=POOL_WAIT_SECONDS,
                pool_pre_ping=True,
                connect_args={
                    "timeout": CONNECT_TIMEOUT_SECONDS,
                    "command_timeout": COMMAND_TIMEOUT_SECONDS,
                    "server_settings": PLANNER_SETTINGS,
                },
            )
            if url
            else None
        )

    async def dispose(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()

    async def run[T](self, scope: Scope, work: Callable[[AsyncConnection], Awaitable[T]]) -> T:
        """Run `work` in one transaction that sees only the rows `scope` allows."""
        try:
            return await self._attempt(scope, work)
        except exc.DBAPIError as error:
            if _sqlstate(error) not in SWAPPED:
                raise _translate(error) from error
        try:
            return await self._attempt(scope, work)
        except exc.DBAPIError as error:
            if _sqlstate(error) in SWAPPED:
                logger.warning("warehouse has no published tables")
                raise AnalyticsUnavailableError from error
            raise _translate(error) from error

    async def _attempt[T](self, scope: Scope, work: Callable[[AsyncConnection], Awaitable[T]]) -> T:
        if self._engine is None:
            raise AnalyticsUnavailableError
        try:
            async with self._engine.begin() as conn:
                await conn.execute(
                    _SET_SCOPE,
                    {
                        "scope": "department" if scope.department_id else "university",
                        "department_id": scope.department_id or "",
                    },
                )
                return await work(conn)
        except (*_CONNECT_ERRORS, exc.TimeoutError) as error:
            # The type only: driver messages can embed host and user names.
            logger.warning("warehouse unavailable: %s", type(error).__name__)
            raise AnalyticsUnavailableError from error


def _sqlstate(error: exc.DBAPIError) -> str:
    return getattr(error.orig, "sqlstate", None) or ""


def _translate(error: exc.DBAPIError) -> Exception:
    state = _sqlstate(error)
    lost = error.connection_invalidated or isinstance(error, exc.InterfaceError)
    if lost or state.startswith(UNAVAILABLE_CLASSES):
        logger.warning("warehouse unavailable: %s %s", type(error.orig).__name__, state)
        return AnalyticsUnavailableError()
    return error
