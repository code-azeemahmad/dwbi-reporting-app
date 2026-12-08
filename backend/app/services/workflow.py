"""Issue status transition policy (ADR-006). Pure functions: no I/O.

The status endpoint never accepts APPROVED -> ASSIGNED; assignment happens only through the
assignment endpoint, which records the assignment and the transition together.
"""

from dataclasses import dataclass

from app.core.errors import DomainValidationError, InvalidTransitionError, PermissionDeniedError
from app.models.enums import IssueStatus as S


@dataclass(frozen=True)
class ActorContext:
    """What the acting user is, relative to one issue."""

    is_officer: bool = False
    is_chairman: bool = False
    is_current_assignee: bool = False
    is_reporter: bool = False

    @property
    def is_manager(self) -> bool:
        return self.is_officer or self.is_chairman


@dataclass(frozen=True)
class IssueContext:
    status: S
    requires_chairman_approval: bool  # financial category or critical priority (ADR-P004)


def _may(actor: ActorContext, issue: IssueContext, target: S) -> bool:
    match (issue.status, target):
        case (S.SUBMITTED, S.UNDER_REVIEW):
            return actor.is_manager
        case (S.SUBMITTED | S.UNDER_REVIEW, S.REJECTED | S.DUPLICATE):
            return actor.is_manager
        case (S.UNDER_REVIEW, S.APPROVED):
            if issue.requires_chairman_approval:
                return actor.is_chairman
            return actor.is_manager
        case (S.ASSIGNED, S.IN_PROGRESS) | (S.IN_PROGRESS, S.RESOLVED):
            return actor.is_manager or actor.is_current_assignee
        case (S.RESOLVED, S.CLOSED):
            return actor.is_manager
        case (S.RESOLVED | S.CLOSED, S.UNDER_REVIEW):  # reopen
            return actor.is_manager or actor.is_reporter
        case _:
            return False


def _structurally_valid(source: S, target: S) -> bool:
    """Whether any role could ever perform source -> target via the status endpoint."""
    full_power = ActorContext(is_officer=True, is_chairman=True, is_current_assignee=True)
    return any(_may(full_power, IssueContext(source, flag), target) for flag in (False, True))


REASON_REQUIRED = frozenset({S.REJECTED, S.DUPLICATE})
REOPENABLE = frozenset({S.RESOLVED, S.CLOSED})


def is_reopen(source: S, target: S) -> bool:
    return source in REOPENABLE and target == S.UNDER_REVIEW


def awaits_chairman_approval(actor: ActorContext, issue: IssueContext) -> bool:
    """True when this manager could approve the issue but for the chairman approval rule."""
    return (
        issue.status == S.UNDER_REVIEW
        and issue.requires_chairman_approval
        and actor.is_manager
        and not actor.is_chairman
    )


def allowed_targets(actor: ActorContext, issue: IssueContext) -> list[S]:
    return [target for target in S if _may(actor, issue, target)]


def check_transition(
    actor: ActorContext, issue: IssueContext, target: S, reason: str | None
) -> None:
    if not _structurally_valid(issue.status, target):
        raise InvalidTransitionError(
            f"Cannot change status from {issue.status.value} to {target.value}",
            details={"from": issue.status.value, "to": target.value},
        )
    if not _may(actor, issue, target):
        if target == S.APPROVED and issue.requires_chairman_approval and actor.is_officer:
            raise PermissionDeniedError(
                "Financial or critical issues must be approved by the chairman",
                code="chairman_approval_required",
            )
        raise PermissionDeniedError("You are not permitted to make this status change")
    if not (reason and reason.strip()):
        if target in REASON_REQUIRED:
            raise DomainValidationError(f"A reason is required to mark an issue {target.value}")
        if is_reopen(issue.status, target):
            raise DomainValidationError("A reason is required to reopen an issue")
