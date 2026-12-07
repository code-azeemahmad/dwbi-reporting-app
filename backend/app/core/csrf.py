"""CSRF defence for cookie-authenticated requests (in addition to SameSite=Lax).

State-changing requests that carry an Origin header must come from an allowed origin.
Requests without an Origin header (non-browser clients) are allowed; browsers always
send Origin on cross-origin and on same-origin POST/PATCH/PUT/DELETE requests.
"""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_body

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class OriginCheckMiddleware:
    def __init__(self, app: ASGIApp, allowed_origins: list[str]) -> None:
        self.app = app
        self.allowed = frozenset(o.rstrip("/") for o in allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in SAFE_METHODS:
            headers = dict(scope["headers"])
            origin = headers.get(b"origin")
            if origin is not None and origin.decode("latin-1").rstrip("/") not in self.allowed:
                response = JSONResponse(
                    status_code=403,
                    content=error_body("origin_not_allowed", "Request origin not allowed"),
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
