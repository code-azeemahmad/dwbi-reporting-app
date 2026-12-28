"""Behaviour the Vercel deployment relies on (ADR-021)."""

import asyncio
from collections.abc import Sequence

import pytest

from app.core.background import FinishBackgroundWorkMiddleware
from app.db.session import build_engine
from app.services import email_service
from app.services.email_service import EmailMessage
from tests.conftest import make_settings

TRANSACTION_POOLER = "postgresql+asyncpg://user:pw@pooler.example.com:6543/postgres"
SESSION_POOLER = "postgresql+asyncpg://user:pw@pooler.example.com:5432/postgres"


class SlowMailer:
    def __init__(self) -> None:
        self.sent = 0

    async def send(self, messages: Sequence[EmailMessage]) -> None:
        await asyncio.sleep(0.01)
        self.sent += len(messages)


async def _call(app, events: list[str], scope_type: str = "http") -> None:
    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        events.append(message["type"])

    await app({"type": scope_type}, receive, send)


async def test_email_is_finished_before_the_request_ends_but_after_the_response() -> None:
    mailer = SlowMailer()
    sent_when_response_left: list[int] = []

    async def endpoint(scope, receive, send) -> None:
        email_service._dispatch(mailer, [EmailMessage("a@example.edu", "Hi", "Body")])
        await send({"type": "http.response.body"})
        sent_when_response_left.append(mailer.sent)

    events: list[str] = []
    await _call(FinishBackgroundWorkMiddleware(endpoint, email_service.drain), events)

    assert events == ["http.response.body"]
    assert sent_when_response_left == [0]  # the client did not wait for the mail server
    assert mailer.sent == 1


async def test_email_is_finished_when_the_endpoint_fails() -> None:
    mailer = SlowMailer()

    async def endpoint(scope, receive, send) -> None:
        email_service._dispatch(mailer, [EmailMessage("a@example.edu", "Hi", "Body")])
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        await _call(FinishBackgroundWorkMiddleware(endpoint, email_service.drain), [])

    assert mailer.sent == 1


async def test_lifespan_does_not_wait_for_email() -> None:
    drained: list[bool] = []

    async def drain() -> None:
        drained.append(True)

    async def endpoint(scope, receive, send) -> None:
        return None

    await _call(FinishBackgroundWorkMiddleware(endpoint, drain), [], scope_type="lifespan")

    assert drained == []


def _connect_args(monkeypatch, url: str) -> dict:
    captured: dict = {}
    from app.db import session as session_module

    real = session_module.create_async_engine

    def spy(*args, **kwargs):
        captured.update(kwargs["connect_args"])
        return real(*args, **kwargs)

    monkeypatch.setattr(session_module, "create_async_engine", spy)
    build_engine(make_settings(database_url=url))
    return captured


def test_transaction_pooler_gets_no_reused_statements(monkeypatch) -> None:
    args = _connect_args(monkeypatch, TRANSACTION_POOLER)

    assert args["statement_cache_size"] == 0
    assert args["prepared_statement_cache_size"] == 0
    name = args["prepared_statement_name_func"]
    assert name() != name()


def test_session_pooler_keeps_the_statement_cache(monkeypatch) -> None:
    args = _connect_args(monkeypatch, SESSION_POOLER)

    assert "statement_cache_size" not in args
    assert "prepared_statement_cache_size" not in args
