"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.background import FinishBackgroundWorkMiddleware
from app.core.cache_headers import NoStoreMiddleware
from app.core.config import Settings, get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import build_engine, build_sessionmaker, warm_pool
from app.db.warehouse import Warehouse
from app.services.email_service import build_mailer
from app.services.email_service import drain as drain_email
from app.services.rate_limit import ACCOUNT_LIMIT_FACTOR, AI_TOTAL_LIMIT_FACTOR, RateLimit
from app.services.storage import build_storage

API_V1_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = build_engine(settings)
        app.state.sessionmaker = build_sessionmaker(engine)
        app.state.warehouse = Warehouse(
            url.get_secret_value() if (url := settings.warehouse_database_url) else None
        )
        # Remote connections take seconds to open; open them now, not on the first pages.
        warmup = (
            asyncio.create_task(warm_pool(engine, settings.db_pool_size))
            if settings.db_pool_warmup
            else None
        )
        try:
            yield
        finally:
            if warmup is not None:
                warmup.cancel()
                await asyncio.gather(warmup, return_exceptions=True)
            await drain_email()
            await app.state.storage.aclose()
            await app.state.warehouse.dispose()
            await engine.dispose()

    is_production = settings.app_env == "production"
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        # Interactive API docs are disabled in production.
        docs_url=None if is_production else "/docs",
        redoc_url=None,
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.storage = build_storage(settings)
    app.state.mailer = build_mailer(settings)
    app.state.login_limiter = RateLimit(
        "login", settings.login_rate_limit_attempts, settings.login_rate_limit_window_seconds
    )
    # Per-account ceiling that rotating source IPs cannot bypass; looser so that one
    # attacker cannot easily lock a legitimate user out from every network.
    app.state.account_login_limiter = RateLimit(
        "account-login",
        settings.login_rate_limit_attempts * ACCOUNT_LIMIT_FACTOR,
        settings.login_rate_limit_window_seconds,
    )
    # One-time email codes, per client IP (requests are cheap to abuse for email spam).
    app.state.otp_request_limiter = RateLimit(
        "otp-request", settings.otp_request_rate_limit, settings.login_rate_limit_window_seconds
    )
    app.state.otp_verify_limiter = RateLimit(
        "otp-verify", settings.otp_verify_rate_limit, settings.login_rate_limit_window_seconds
    )
    # Per recipient, so no one can flood an inbox (or an account owner with warnings).
    app.state.otp_email_limiter = RateLimit(
        "otp-email", settings.otp_email_rate_limit, settings.login_rate_limit_window_seconds
    )

    # Each question or report costs seconds of computing or a paid request.
    app.state.assistant_total_limiter = RateLimit(
        "assistant-all",
        settings.ai_rate_limit * AI_TOTAL_LIMIT_FACTOR,
        settings.ai_rate_limit_window_seconds,
    )
    app.state.assistant_limiter = RateLimit(
        "assistant", settings.ai_rate_limit, settings.ai_rate_limit_window_seconds
    )

    register_exception_handlers(app)
    # Middleware order: the last added runs first. CORS must wrap the origin check so
    # rejected responses still carry CORS headers for allowed origins.
    app.add_middleware(NoStoreMiddleware, path_prefix=API_V1_PREFIX)
    app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.cors_origins)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
        # Lets the web app read the name of a downloaded file.
        expose_headers=["Content-Disposition"],
    )
    app.add_middleware(FinishBackgroundWorkMiddleware, drain=drain_email)
    app.include_router(api_router, prefix=API_V1_PREFIX)
    return app
