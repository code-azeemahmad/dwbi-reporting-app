"""Finish background work inside the request that started it (ADR-021)."""

from collections.abc import Awaitable, Callable

from starlette.types import ASGIApp, Receive, Scope, Send


class FinishBackgroundWorkMiddleware:
    """Keep a request open until background work is done; the client already has its response.

    A serverless host may freeze the process as soon as the request ends, which would lose
    an email that is still being sent.
    """

    def __init__(self, app: ASGIApp, drain: Callable[[], Awaitable[None]]) -> None:
        self.app = app
        self.drain = drain

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        finally:
            await self.drain()
