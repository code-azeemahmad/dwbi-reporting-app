"""Exhaustive status-transition matrix: every (from, to, actor) combination."""

import itertools

import pytest

from app.core.errors import DomainValidationError, InvalidTransitionError, PermissionDeniedError
from app.models.enums import IssueStatus as S
from app.services.workflow import ActorContext, IssueContext, allowed_targets, check_transition

OFFICER = ActorContext(is_officer=True)
CHAIRMAN = ActorContext(is_chairman=True)
ASSIGNEE = ActorContext(is_current_assignee=True)
NOBODY = ActorContext()  # teacher/reporter, admin, unrelated staff

ACTORS = {"officer": OFFICER, "chairman": CHAIRMAN, "assignee": ASSIGNEE, "nobody": NOBODY}

# (from, to) -> actors allowed, for an ordinary issue
EXPECTED = {
    (S.SUBMITTED, S.UNDER_REVIEW): {"officer", "chairman"},
    (S.SUBMITTED, S.REJECTED): {"officer", "chairman"},
    (S.SUBMITTED, S.DUPLICATE): {"officer", "chairman"},
    (S.UNDER_REVIEW, S.REJECTED): {"officer", "chairman"},
    (S.UNDER_REVIEW, S.DUPLICATE): {"officer", "chairman"},
    (S.UNDER_REVIEW, S.APPROVED): {"officer", "chairman"},
    (S.ASSIGNED, S.IN_PROGRESS): {"officer", "chairman", "assignee"},
    (S.IN_PROGRESS, S.RESOLVED): {"officer", "chairman", "assignee"},
    (S.RESOLVED, S.CLOSED): {"officer", "chairman"},
}


@pytest.mark.parametrize(
    ("source", "target", "actor_name"),
    list(itertools.product(list(S), list(S), list(ACTORS))),
)
def test_transition_matrix(source: S, target: S, actor_name: str) -> None:
    actor = ACTORS[actor_name]
    issue = IssueContext(status=source, requires_chairman_approval=False)
    allowed = actor_name in EXPECTED.get((source, target), set())

    if allowed:
        check_transition(actor, issue, target, reason="because")
        assert target in allowed_targets(actor, issue)
    else:
        with pytest.raises((InvalidTransitionError, PermissionDeniedError)):
            check_transition(actor, issue, target, reason="because")
        assert target not in allowed_targets(actor, issue)


def test_assignment_transition_not_available_via_status_change() -> None:
    issue = IssueContext(status=S.APPROVED, requires_chairman_approval=False)

    with pytest.raises(InvalidTransitionError):
        check_transition(CHAIRMAN, issue, S.ASSIGNED, None)


def test_terminal_states_have_no_exits() -> None:
    for terminal in (S.CLOSED, S.REJECTED, S.DUPLICATE):
        issue = IssueContext(status=terminal, requires_chairman_approval=False)
        assert allowed_targets(ActorContext(True, True, True), issue) == []


@pytest.mark.parametrize("target", [S.REJECTED, S.DUPLICATE])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_reason_required_for_rejection_and_duplicate(target: S, reason: str | None) -> None:
    issue = IssueContext(status=S.SUBMITTED, requires_chairman_approval=False)

    with pytest.raises(DomainValidationError):
        check_transition(OFFICER, issue, target, reason)


def test_financial_or_critical_approval_requires_chairman() -> None:
    issue = IssueContext(status=S.UNDER_REVIEW, requires_chairman_approval=True)

    with pytest.raises(PermissionDeniedError) as exc:
        check_transition(OFFICER, issue, S.APPROVED, None)
    assert exc.value.code == "chairman_approval_required"
    check_transition(CHAIRMAN, issue, S.APPROVED, None)
