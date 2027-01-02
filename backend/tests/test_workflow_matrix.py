"""Exhaustive status-transition matrix: every (from, to, actor) combination."""

import itertools

import pytest

from app.core.errors import DomainValidationError, InvalidTransitionError, PermissionDeniedError
from app.models.enums import IssueStatus as S
from app.services.workflow import ActorContext, allowed_targets, check_transition

CHAIRMAN = ActorContext(is_chairman=True)
# The chairman of an issue that a maintenance officer is handling (ADR-024).
CHAIRMAN_WAITING = ActorContext(is_chairman=True, has_officer=True)
OFFICER = ActorContext(is_officer=True, has_officer=True)
REPORTER = ActorContext(is_reporter=True)
NOBODY = ActorContext()  # other teachers, administrators, other departments' chairmen
EVERYONE = ActorContext(is_chairman=True, is_reporter=True, is_officer=True, has_officer=True)

ACTORS = {
    "chairman": CHAIRMAN,
    "chairman_waiting": CHAIRMAN_WAITING,
    "officer": OFFICER,
    "reporter": REPORTER,
    "nobody": NOBODY,
}
CHAIRMEN = {"chairman", "chairman_waiting"}

# (from, to) -> actors allowed
EXPECTED = {
    (S.SUBMITTED, S.UNDER_REVIEW): CHAIRMEN,
    (S.SUBMITTED, S.REJECTED): CHAIRMEN,
    (S.SUBMITTED, S.DUPLICATE): CHAIRMEN,
    (S.UNDER_REVIEW, S.REJECTED): CHAIRMEN,
    (S.UNDER_REVIEW, S.DUPLICATE): CHAIRMEN,
    (S.UNDER_REVIEW, S.APPROVED): CHAIRMEN,
    (S.APPROVED, S.ASSIGNED): CHAIRMEN,
    (S.APPROVED, S.IN_PROGRESS): CHAIRMEN,
    # Taken back by the chairman, or returned by the officer.
    (S.ASSIGNED, S.APPROVED): {*CHAIRMEN, "officer"},
    (S.ASSIGNED, S.IN_PROGRESS): {"officer"},
    # Whoever runs the repair reports it done.
    (S.IN_PROGRESS, S.RESOLVED): {"chairman", "officer"},
    (S.RESOLVED, S.CLOSED): CHAIRMEN,
    # Reopening (ADR-009): reporter or chairman, reason required.
    (S.RESOLVED, S.UNDER_REVIEW): {*CHAIRMEN, "reporter"},
    (S.CLOSED, S.UNDER_REVIEW): {*CHAIRMEN, "reporter"},
}


@pytest.mark.parametrize(
    ("source", "target", "actor_name"),
    list(itertools.product(list(S), list(S), list(ACTORS))),
)
def test_transition_matrix(source: S, target: S, actor_name: str) -> None:
    actor = ACTORS[actor_name]

    if actor_name in EXPECTED.get((source, target), set()):
        check_transition(actor, source, target, reason="because")
        assert target in allowed_targets(actor, source)
    else:
        with pytest.raises((InvalidTransitionError, PermissionDeniedError)):
            check_transition(actor, source, target, reason="because")
        assert target not in allowed_targets(actor, source)


def test_rejected_and_duplicate_are_final() -> None:
    for final in (S.REJECTED, S.DUPLICATE):
        assert allowed_targets(EVERYONE, final) == []


def test_closed_issue_can_only_be_reopened() -> None:
    assert allowed_targets(EVERYONE, S.CLOSED) == [S.UNDER_REVIEW]


@pytest.mark.parametrize("source", [S.RESOLVED, S.CLOSED])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_reopening_requires_reason(source: S, reason: str | None) -> None:
    with pytest.raises(DomainValidationError):
        check_transition(REPORTER, source, S.UNDER_REVIEW, reason)


@pytest.mark.parametrize("target", [S.REJECTED, S.DUPLICATE])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_reason_required_for_rejection_and_duplicate(target: S, reason: str | None) -> None:
    with pytest.raises(DomainValidationError):
        check_transition(CHAIRMAN, S.SUBMITTED, target, reason)


@pytest.mark.parametrize("actor", [CHAIRMAN_WAITING, OFFICER])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_giving_an_issue_back_requires_reason(actor: ActorContext, reason: str | None) -> None:
    with pytest.raises(DomainValidationError):
        check_transition(actor, S.ASSIGNED, S.APPROVED, reason)
