"""Email for key events (owner decision 2026-12-07).

Queued in the transaction, sent only after commit.
"""

import smtplib
import uuid
from collections.abc import Sequence
from email.message import EmailMessage as MimeMessage

import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Issue, User
from app.services import email_service
from app.services.email_service import EmailMessage, SmtpMailer, build_mailer
from tests.conftest import LoginAs, make_settings
from tests.issue_helpers import API, create_issue, make_dept, set_status


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    async def send(self, messages: Sequence[EmailMessage]) -> None:
        self.sent.extend(messages)


@pytest.fixture
def mailer(app: FastAPI) -> FakeMailer:
    fake = FakeMailer()
    app.state.mailer = fake
    return fake


async def _sent(mailer: FakeMailer) -> list[EmailMessage]:
    await email_service.drain()
    return mailer.sent


async def test_status_change_emails_the_reporter(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await create_issue(teacher, d)

    assert (await set_status(chairman, issue["id"], "under_review")).status_code == 200

    [message] = await _sent(mailer)
    assert message.to == d.teacher.email
    assert issue["issue_number"] in message.subject
    assert "under review" in message.subject
    assert f"/issues/{issue['id']}" in message.body


async def test_chairman_is_emailed_when_an_urgent_issue_is_submitted(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)

    await create_issue(teacher, d, priority="critical")
    await create_issue(teacher, d, category_id=str(d.financial.id))
    await create_issue(teacher, d)  # ordinary: in-app notification only

    messages = await _sent(mailer)
    assert [m.to for m in messages] == [d.chairman.email] * 2
    assert all("Approval required" in m.subject for m in messages)


@pytest.mark.parametrize("escalation", ["priority", "category"])
async def test_chairman_is_alerted_once_when_a_report_becomes_urgent(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer, escalation: str
) -> None:
    d = await make_dept(db)
    urgent = {"priority": "critical"}
    if escalation == "category":
        urgent = {"category_id": str(d.financial.id)}
    teacher = await login_as(d.teacher)
    issue = await create_issue(teacher, d)

    for change in ({"title": "Sparks from socket"}, urgent, {"title": "Fire"}):
        response = await teacher.patch(f"{API}/issues/{issue['id']}", json=change)
        assert response.status_code == 200, response.text

    assert [m.to for m in await _sent(mailer)] == [d.chairman.email]
    chairman = await login_as(d.chairman)
    items = (await chairman.get(f"{API}/notifications")).json()["items"]
    alerts = [n for n in items if "urgent" in n["title"]]
    assert len(alerts) == 1  # the app is the record: email can be off or lost


async def test_chairman_is_emailed_when_an_urgent_issue_is_reopened(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await create_issue(teacher, d, priority="critical")
    for status in ("under_review", "approved", "in_progress", "resolved"):
        assert (await set_status(chairman, issue["id"], status)).status_code == 200
    await email_service.drain()
    mailer.sent.clear()

    assert (await set_status(teacher, issue["id"], "under_review", "Again")).status_code == 200

    assert d.chairman.email in {m.to for m in await _sent(mailer)}


async def test_actor_and_inactive_users_are_not_emailed(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await create_issue(teacher, d, priority="critical")
    await email_service.drain()
    mailer.sent.clear()
    await db.execute(update(User).where(User.id == d.teacher.id).values(is_active=False))
    await db.commit()

    assert (await set_status(chairman, issue["id"], "under_review")).status_code == 200

    recipients = {m.to for m in await _sent(mailer)}
    assert d.chairman.email not in recipients  # the actor
    assert d.teacher.email not in recipients  # deactivated reporter


async def test_failed_change_sends_nothing(
    db: AsyncSession, login_as: LoginAs, mailer: FakeMailer
) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await create_issue(teacher, d)

    rejected = await set_status(chairman, issue["id"], "closed")

    assert rejected.status_code == 409
    assert await _sent(mailer) == []


async def test_no_mailer_means_no_email_and_no_error(
    db: AsyncSession, login_as: LoginAs, app: FastAPI
) -> None:
    assert app.state.mailer is None  # SMTP is not configured in tests
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    chairman = await login_as(d.chairman)
    issue = await create_issue(teacher, d)

    assert (await set_status(chairman, issue["id"], "under_review")).status_code == 200


# --- SMTP transport -------------------------------------------------------------------


class FakeSMTP:
    instances: list["FakeSMTP"] = []
    fail_on_send = False

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host, self.port, self.timeout = host, port, timeout
        self.calls: list[str] = []
        self.messages: list[MimeMessage] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        self.calls.append("quit")

    def starttls(self, context: object = None) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        self.calls.append(f"login:{user}")

    def send_message(self, message: MimeMessage) -> None:
        if FakeSMTP.fail_on_send:
            raise smtplib.SMTPException("boom")
        self.messages.append(message)


def _smtp_settings(**overrides: object):
    values: dict[str, object] = {
        "smtp_host": "smtp.example.edu",
        "smtp_port": 587,
        "smtp_username": "mailer",
        "smtp_password": "not-a-real-password",
        "smtp_from": "Facility Issues <no-reply@example.edu>",
    }
    values.update(overrides)
    return make_settings(**values)


async def test_smtp_mailer_uses_starttls_login_and_one_connection(monkeypatch) -> None:
    FakeSMTP.instances.clear()
    FakeSMTP.fail_on_send = False
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    mailer = build_mailer(_smtp_settings())
    assert isinstance(mailer, SmtpMailer)

    await mailer.send(
        [
            EmailMessage(to="a@example.edu", subject="One", body="Body one"),
            EmailMessage(to="b@example.edu", subject="Two", body="Body two"),
        ]
    )

    [conn] = FakeSMTP.instances
    assert (conn.host, conn.port) == ("smtp.example.edu", 587)
    assert conn.calls == ["starttls", "login:mailer", "quit"]
    assert [m["To"] for m in conn.messages] == ["a@example.edu", "b@example.edu"]
    assert conn.messages[0]["From"] == "Facility Issues <no-reply@example.edu>"
    assert conn.messages[0]["Subject"] == "One"
    assert conn.messages[0].get_content().strip() == "Body one"


async def test_smtp_failure_is_logged_not_raised(monkeypatch, caplog) -> None:
    FakeSMTP.instances.clear()
    FakeSMTP.fail_on_send = True
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    mailer = build_mailer(_smtp_settings())

    await mailer.send([EmailMessage(to="a@example.edu", subject="S", body="B")])

    assert "email delivery failed" in caplog.text
    assert "not-a-real-password" not in caplog.text
    FakeSMTP.fail_on_send = False


def test_mailer_is_disabled_without_smtp_host() -> None:
    assert build_mailer(make_settings()) is None


def test_smtp_host_requires_from_address() -> None:
    with pytest.raises(ValidationError):
        _smtp_settings(smtp_from=None)


def test_header_injection_in_subject_is_rejected() -> None:
    with pytest.raises(ValueError):
        EmailMessage(to="a@example.edu", subject="Hi\r\nBcc: x@evil.test", body="B")


async def test_rollback_discards_queued_email(db: AsyncSession, login_as: LoginAs) -> None:
    d = await make_dept(db)
    teacher = await login_as(d.teacher)
    created = await create_issue(teacher, d)
    issue = await db.get(Issue, uuid.UUID(created["id"]))
    # The rollback below expires every loaded object; keep plain values.
    reporter_id, reporter_email, chairman_id = d.teacher.id, d.teacher.email, d.chairman.id
    fake = FakeMailer()
    email_service.attach_outbox(db, fake, "https://issues.example.edu")

    await email_service.queue_email(
        db, [reporter_id], actor_id=chairman_id, issue=issue, subject="S", message="M"
    )
    await db.rollback()
    await db.commit()
    assert await _sent(fake) == []
    await db.refresh(issue)  # rollback expired it

    await email_service.queue_email(
        db, [reporter_id], actor_id=chairman_id, issue=issue, subject="S", message="M"
    )
    await db.commit()
    [message] = await _sent(fake)
    assert message.to == reporter_email
    assert f"https://issues.example.edu/issues/{issue.id}" in message.body
