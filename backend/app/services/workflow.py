"""Issue status transition policy (ADR-014, ADR-024). Pure functions: no I/O.

The department's chairman drives every step until the issue is handed to a maintenance
officer, who then starts and finishes the work. The reporter may only reopen.
"""

from dataclasses import dataclass

from app.core.errors import DomainValidationError, InvalidTransitionError, PermissionDeniedError
from app.models.enums import IssueStatus as S


@dataclass(frozen=True)
class ActorContext:
    """What the acting user is, relative to one issue."""

    is_chairman: bool = False
    is_reporter: bool = False
    # The maintenance officer the issue is assigned to now.
    is_officer: bool = False
    # Whether any officer has the issue now, whoever is acting.
    has_officer: bool = False


REASON_REQUIRED = frozenset({S.REJECTED, S.DUPLICATE})
REOPENABLE = frozenset({S.RESOLVED, S.CLOSED})

TRANSITIONS: dict[S, frozenset[S]] = {
    S.SUBMITTED: frozenset({S.UNDER_REVIEW, S.REJECTED, S.DUPLICATE}),
    S.UNDER_REVIEW: frozenset({S.APPROVED, S.REJECTED, S.DUPLICATE}),
    S.APPROVED: frozenset({S.ASSIGNED, S.IN_PROGRESS}),
    S.ASSIGNED: frozenset({S.APPROVED, S.IN_PROGRESS}),
    S.IN_PROGRESS: frozenset({S.RESOLVED}),
    S.RESOLVED: frozenset({S.CLOSED, S.UNDER_REVIEW}),
    S.CLOSED: frozenset({S.UNDER_REVIEW}),
}


def is_reopen(source: S, target: S) -> bool:
    return source in REOPENABLE and target == S.UNDER_REVIEW


def is_give_back(source: S, target: S) -> bool:
    """Returned by the officer, or taken back by the chairman, before work started."""
    return source == S.ASSIGNED and target == S.APPROVED


def _is_valid(source: S, target: S) -> bool:
    return target in TRANSITIONS.get(source, frozenset())


def _may(actor: ActorContext, source: S, target: S) -> bool:
    if not _is_valid(source, target):
        return False
    if is_reopen(source, target):
        return actor.is_chairman or actor.is_reporter
    if is_give_back(source, target):
        return actor.is_chairman or actor.is_officer
    if source == S.ASSIGNED:
        return actor.is_officer
    if target == S.RESOLVED and actor.has_officer:
        return actor.is_officer
    return actor.is_chairman


def allowed_targets(actor: ActorContext, source: S) -> list[S]:
    return [target for target in S if _may(actor, source, target)]


def check_transition(actor: ActorContext, source: S, target: S, reason: str | None) -> None:
    if not _is_valid(source, target):
        raise InvalidTransitionError(
            f"Cannot change status from {source.value} to {target.value}",
            details={"from": source.value, "to": target.value},
        )
    if not _may(actor, source, target):
        raise PermissionDeniedError("You are not permitted to make this status change")
    if not (reason and reason.strip()):
        if target in REASON_REQUIRED:
            raise DomainValidationError(f"A reason is required to mark an issue {target.value}")
        if is_reopen(source, target):
            raise DomainValidationError("A reason is required to reopen an issue")
        if is_give_back(source, target):
            raise DomainValidationError("A reason is required to take an issue off maintenance")
