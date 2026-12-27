"""Exhaustive status-transition matrix: every (from, to, actor) combination."""

import itertools

import pytest

from app.core.errors import DomainValidationError, InvalidTransitionError, PermissionDeniedError
from app.models.enums import IssueStatus as S
from app.services.workflow import ActorContext, allowed_targets, check_transition

CHAIRMAN = ActorContext(is_chairman=True)
REPORTER = ActorContext(is_reporter=True)
NOBODY = ActorContext()  # other teachers, administrators, other departments' chairmen
EVERYONE = ActorContext(is_chairman=True, is_reporter=True)

ACTORS = {"chairman": CHAIRMAN, "reporter": REPORTER, "nobody": NOBODY}

# (from, to) -> actors allowed
EXPECTED = {
    (S.SUBMITTED, S.UNDER_REVIEW): {"chairman"},
    (S.SUBMITTED, S.REJECTED): {"chairman"},
    (S.SUBMITTED, S.DUPLICATE): {"chairman"},
    (S.UNDER_REVIEW, S.REJECTED): {"chairman"},
    (S.UNDER_REVIEW, S.DUPLICATE): {"chairman"},
    (S.UNDER_REVIEW, S.APPROVED): {"chairman"},
    (S.APPROVED, S.IN_PROGRESS): {"chairman"},
    (S.IN_PROGRESS, S.RESOLVED): {"chairman"},
    (S.RESOLVED, S.CLOSED): {"chairman"},
    # Reopening (ADR-009): reporter or chairman, reason required.
    (S.RESOLVED, S.UNDER_REVIEW): {"chairman", "reporter"},
    (S.CLOSED, S.UNDER_REVIEW): {"chairman", "reporter"},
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
