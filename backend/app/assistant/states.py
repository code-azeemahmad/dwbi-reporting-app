"""Words for the state an issue is in: "in progress", "rejected", "closed"."""

import re
from dataclasses import dataclass
from typing import Literal

from app.models.enums import DONE_STATUSES, IssueStatus

StateName = Literal[
    "in-progress",
    "under-review",
    "new",
    "with-maintenance",
    "approved",
    "rejected",
    "duplicate",
    "closed",
]


@dataclass(frozen=True)
class State:
    says: str
    status: IssueStatus
    # Where an issue is today. When it got there is not asked, so a period makes no sense.
    only_now: bool = True


# The most specific words first.
STATES: dict[StateName, State] = {
    "in-progress": State(
        r"\bin progress\b|\bbeing (repaired|fixed)\b|\bworked on\b", IssueStatus.IN_PROGRESS
    ),
    "under-review": State(r"\b(under|in) review\b", IssueStatus.UNDER_REVIEW),
    "with-maintenance": State(r"\b(with|sent to) maintenance\b", IssueStatus.ASSIGNED),
    "approved": State(r"\bapproved\b", IssueStatus.APPROVED),
    "rejected": State(r"\brejected\b", IssueStatus.REJECTED, only_now=False),
    "duplicate": State(r"\bduplicates?\b", IssueStatus.DUPLICATE, only_now=False),
    "closed": State(r"\bclosed\b", IssueStatus.CLOSED, only_now=False),
    "new": State(r"\bnew\b", IssueStatus.SUBMITTED),
}
OPEN = [s for s in IssueStatus if s not in DONE_STATUSES]
RESOLVED = [IssueStatus.RESOLVED, IssueStatus.CLOSED]


def find_state(text: str, *, has_period: bool) -> StateName | None:
    for name, state in STATES.items():
        # "New issues this month" are those reported this month, whatever became of them.
        if re.search(state.says, text) and not (name == "new" and has_period):
            return name
    return None
