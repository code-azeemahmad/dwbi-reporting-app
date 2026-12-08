"""Email for key events (owner decision 2026-12-07).

Services queue messages on the database session while the transaction is open. A
session hook hands them to the mailer only after a successful commit, and drops them on
rollback, so nobody is emailed about a change that did not happen. Sending runs in a
background task and never fails the request: errors are logged without recipients,
credentials or message content. Off unless SMTP_HOST is configured.
"""

import asyncio
import logging
import smtplib
import ssl
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from typing import Protocol

from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Issue, User

logger = logging.getLogger(__name__)

_MAILER_KEY = "email.mailer"
_LINK_BASE_KEY = "email.link_base"
_OUTBOX_KEY = "email.outbox"
_SIGNATURE = "\n\n-- \nFacility Issues. This is an automatic message; replies are not read."
_background: set[asyncio.Task[None]] = set()


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str

    def __post_init__(self) -> None:
        for value in (self.to, self.subject):
            if "\r" in value or "\n" in value:
                raise ValueError("Email headers must not contain line breaks")


class Mailer(Protocol):
    async def send(self, messages: Sequence[EmailMessage]) -> None: ...


class SmtpMailer:
    """Plain-text email over SMTP (stdlib), one connection per batch, in a worker thread."""

    def __init__(self, settings: Settings) -> None:
        self._host = settings.smtp_host or ""
        self._port = settings.smtp_port
        self._security = settings.smtp_security
        self._username = settings.smtp_username
        self._password = settings.smtp_password
        self._sender = settings.smtp_from or ""
        self._timeout = settings.smtp_timeout_seconds

    async def send(self, messages: Sequence[EmailMessage]) -> None:
        if not messages:
            return
        try:
            await asyncio.to_thread(self._send_sync, messages)
        except Exception as exc:  # noqa: BLE001 - delivery must never break the app
            logger.warning(
                "email delivery failed (%s, %d message(s))", type(exc).__name__, len(messages)
            )

    def _send_sync(self, messages: Sequence[EmailMessage]) -> None:
        context = ssl.create_default_context()
        if self._security == "ssl":
            conn = smtplib.SMTP_SSL(self._host, self._port, timeout=self._timeout, context=context)
        else:
            conn = smtplib.SMTP(self._host, self._port, timeout=self._timeout)
        with conn:
            if self._security == "starttls":
                conn.starttls(context=context)
            if self._username and self._password:
                conn.login(self._username, self._password.get_secret_value())
            for message in messages:
                conn.send_message(self._mime(message))

    def _mime(self, message: EmailMessage) -> MimeMessage:
        mime = MimeMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        return mime


def build_mailer(settings: Settings) -> Mailer | None:
    return SmtpMailer(settings) if settings.smtp_host else None


def link_base(settings: Settings) -> str:
    base = settings.app_public_url or (settings.cors_origins[0] if settings.cors_origins else "")
    return base.rstrip("/")


def attach_outbox(session: AsyncSession, mailer: Mailer | None, base_url: str) -> None:
    """Enable email on this request's session: send queued messages after commit only."""
    if mailer is None:
        return
    session.info[_MAILER_KEY] = mailer
    session.info[_LINK_BASE_KEY] = base_url
    sync_session = session.sync_session

    @event.listens_for(sync_session, "after_commit")
    def _after_commit(sess: Session) -> None:
        messages = sess.info.pop(_OUTBOX_KEY, None)
        if messages:
            _dispatch(mailer, messages)

    @event.listens_for(sync_session, "after_soft_rollback")
    def _after_rollback(sess: Session, previous_transaction: object) -> None:
        sess.info.pop(_OUTBOX_KEY, None)


def _dispatch(mailer: Mailer, messages: list[EmailMessage]) -> None:
    task = asyncio.get_running_loop().create_task(mailer.send(messages))
    _background.add(task)
    task.add_done_callback(_background.discard)


async def drain() -> None:
    """Wait for in-flight sends (shutdown, tests)."""
    while _background:
        await asyncio.gather(*list(_background), return_exceptions=True)


async def queue_email(
    db: AsyncSession,
    recipients: Iterable[uuid.UUID | None],
    *,
    actor_id: uuid.UUID,
    issue: Issue,
    subject: str,
    message: str,
) -> None:
    """Queue one email per distinct active recipient (never the actor). Caller commits."""
    if _MAILER_KEY not in db.info:
        return
    ids = {r for r in recipients if r is not None and r != actor_id}
    if not ids:
        return
    emails = await db.scalars(select(User.email).where(User.id.in_(ids), User.is_active.is_(True)))
    link = f"{db.info[_LINK_BASE_KEY]}/issues/{issue.id}"
    body = f"{issue.issue_number}: {issue.title}\n\n{message}\n\nOpen the issue: {link}{_SIGNATURE}"
    outbox: list[EmailMessage] = db.info.setdefault(_OUTBOX_KEY, [])
    outbox.extend(EmailMessage(to=email, subject=subject, body=body) for email in emails)


def can_send(db: AsyncSession) -> bool:
    """True when this request's session has a mailer attached (SMTP configured)."""
    return _MAILER_KEY in db.info


def app_link(db: AsyncSession, path: str) -> str:
    return f"{db.info.get(_LINK_BASE_KEY, '')}{path}"


def queue_message(db: AsyncSession, to: str, subject: str, text: str) -> None:
    """Queue one email to an address (sent after commit). Caller commits."""
    if not can_send(db):
        return
    outbox: list[EmailMessage] = db.info.setdefault(_OUTBOX_KEY, [])
    outbox.append(EmailMessage(to=to, subject=subject, body=f"{text}{_SIGNATURE}"))
