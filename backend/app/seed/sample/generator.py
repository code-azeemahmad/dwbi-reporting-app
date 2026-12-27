"""Generates sample issues with complete status histories. Pure: no database, no clock."""

import math
import random
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models.enums import IssuePriority, IssueStatus
from app.seed.sample import profiles as p
from app.services import workflow

S = IssueStatus
DEFAULT_SEED = 2026
DEFAULT_COUNT = 6000
WINDOW_DAYS = 548  # 18 months
DUPLICATE_WINDOW = timedelta(days=30)

CAMPUS_TIME = timezone(timedelta(hours=5), "PKT")
OPENING_HOUR, CLOSING_HOUR = 8, 17
SATURDAY = 5


@dataclass(frozen=True)
class SampleRoom:
    id: uuid.UUID
    floor_id: uuid.UUID
    building_id: uuid.UUID
    label: str


@dataclass(frozen=True)
class SampleDepartment:
    id: uuid.UUID
    code: str
    chairman_id: uuid.UUID
    teacher_ids: tuple[uuid.UUID, ...]
    rooms: tuple[SampleRoom, ...]


@dataclass(frozen=True)
class SampleCategory:
    id: uuid.UUID
    name: str
    is_financial: bool


@dataclass(frozen=True)
class SampleEvent:
    old_status: IssueStatus | None
    new_status: IssueStatus
    changed_by: uuid.UUID
    at: datetime
    reason: str | None = None


@dataclass(frozen=True)
class SampleIssue:
    id: uuid.UUID
    department_id: uuid.UUID
    category_id: uuid.UUID
    room_id: uuid.UUID | None
    floor_id: uuid.UUID | None
    building_id: uuid.UUID | None
    created_by: uuid.UUID
    title: str
    description: str
    priority: IssuePriority
    created_at: datetime
    events: tuple[SampleEvent, ...] = ()
    estimated_cost: Decimal | None = None
    requested_budget: Decimal | None = None
    justification: str | None = None
    duplicate_of_id: uuid.UUID | None = None

    @property
    def status(self) -> IssueStatus:
        return self.events[-1].new_status

    def _reached(self, status: IssueStatus) -> datetime | None:
        """When the issue reached `status`, unless it was reopened afterwards."""
        for event in reversed(self.events):
            if event.new_status == status:
                return event.at
            if event.new_status == S.UNDER_REVIEW:
                return None
        return None

    @property
    def resolved_at(self) -> datetime | None:
        return self._reached(S.RESOLVED)

    @property
    def closed_at(self) -> datetime | None:
        return self._reached(S.CLOSED)


def _uuid(rng: random.Random) -> uuid.UUID:
    return uuid.UUID(int=rng.getrandbits(128), version=4)


def _weighted(rng: random.Random, weights: dict):
    return rng.choices(list(weights), list(weights.values()))[0]


def _profile(category: SampleCategory) -> p.CategoryProfile:
    return p.CATEGORY_PROFILES.get(category.name, p.DEFAULT_PROFILE)


def _next_working_time(rng: random.Random, at: datetime) -> datetime:
    """`at`, or a time early on the next working day when the campus is closed."""
    local = at.astimezone(CAMPUS_TIME)
    if local.weekday() < SATURDAY and OPENING_HOUR <= local.hour < CLOSING_HOUR:
        return at
    day = local if local.hour < OPENING_HOUR else local + timedelta(days=1)
    while day.weekday() >= SATURDAY:
        day += timedelta(days=1)
    opening = day.replace(hour=OPENING_HOUR, minute=0, second=0, microsecond=0)
    return (opening + timedelta(seconds=rng.randint(60, 2 * 3600))).astimezone(at.tzinfo)


class _History:
    """Walks one issue through the workflow until it is finished or `now` is reached."""

    def __init__(
        self,
        rng: random.Random,
        issue: SampleIssue,
        department: SampleDepartment,
        slowness: float,
        now: datetime,
    ) -> None:
        self._rng, self._issue, self._department, self._now = rng, issue, department, now
        self._slowness = slowness * p.PRIORITY_SPEED[issue.priority]
        self.events = [SampleEvent(None, S.SUBMITTED, issue.created_by, issue.created_at)]

    def _advance(
        self, target: IssueStatus, hours: float, reason: str | None = None, by_reporter=False
    ) -> bool:
        """Append one transition; False when it would happen after `now`."""
        rng, last = self._rng, self.events[-1]
        delay = hours * self._slowness * rng.lognormvariate(0, p.SPREAD)
        if rng.random() < p.STALL_RATE:
            delay *= p.STALL_FACTOR
        at = _next_working_time(rng, last.at + timedelta(minutes=5, hours=delay))
        if at > self._now:
            return False
        actor = workflow.ActorContext(is_chairman=not by_reporter, is_reporter=by_reporter)
        workflow.check_transition(actor, last.new_status, target, reason)
        user = self._issue.created_by if by_reporter else self._department.chairman_id
        self.events.append(SampleEvent(last.new_status, target, user, at, reason))
        return True

    def _repair(self) -> bool:
        return (
            self._advance(S.APPROVED, p.HOURS_TO_APPROVE)
            and self._advance(S.IN_PROGRESS, p.HOURS_TO_START)
            and self._advance(S.RESOLVED, p.HOURS_TO_RESOLVE)
        )

    def run(self) -> tuple[SampleEvent, ...]:
        rng = self._rng
        if not self._advance(S.UNDER_REVIEW, p.HOURS_TO_REVIEW):
            return tuple(self.events)
        if self._issue.duplicate_of_id is not None:
            self._advance(S.DUPLICATE, p.HOURS_TO_APPROVE, p.DUPLICATE_REASON)
            return tuple(self.events)
        if rng.random() < p.REJECT_RATE:
            self._advance(S.REJECTED, p.HOURS_TO_APPROVE, rng.choice(p.REJECT_REASONS))
            return tuple(self.events)
        if not self._repair():
            return tuple(self.events)
        if rng.random() < p.REOPEN_RATE:
            reason = rng.choice(p.REOPEN_REASONS)
            reopened = self._advance(S.UNDER_REVIEW, p.HOURS_TO_CLOSE, reason, by_reporter=True)
            if not (reopened and self._repair()):
                return tuple(self.events)
        self._advance(S.CLOSED, p.HOURS_TO_CLOSE)
        return tuple(self.events)


class _Calendar:
    """Picks report times: busier weekdays, seasonal peaks, slow growth as staff join."""

    def __init__(self, now: datetime) -> None:
        self._start = now - timedelta(days=WINDOW_DAYS)
        self._days = [self._start + timedelta(days=n) for n in range(WINDOW_DAYS)]
        self._weights: dict[str, list[float]] = {}

    def _day_weights(self, profile: p.CategoryProfile) -> list[float]:
        return [
            p.WEEKDAY_WEIGHTS[day.astimezone(CAMPUS_TIME).weekday()]
            * profile.seasonality.get(day.astimezone(CAMPUS_TIME).month, 1.0)
            * (0.8 + 0.4 * n / WINDOW_DAYS)
            for n, day in enumerate(self._days)
        ]

    def pick(self, rng: random.Random, category: SampleCategory) -> datetime:
        if category.name not in self._weights:
            self._weights[category.name] = self._day_weights(_profile(category))
        day = rng.choices(self._days, self._weights[category.name])[0].astimezone(CAMPUS_TIME)
        opening = day.replace(hour=OPENING_HOUR, minute=0, second=0, microsecond=0)
        seconds = rng.randrange((CLOSING_HOUR - OPENING_HOUR) * 3600)
        return (opening + timedelta(seconds=seconds)).astimezone(self._start.tzinfo)


def _round_up(value: float, step: int = 500) -> Decimal:
    return Decimal(math.ceil(value / step) * step)


def _draft(
    rng: random.Random,
    department: SampleDepartment,
    room_weights: list[float],
    category: SampleCategory,
    created_at: datetime,
) -> SampleIssue:
    profile = _profile(category)
    # Budget requests are often for the whole department rather than one room.
    room = None
    if not category.is_financial or rng.random() < 0.4:
        room = rng.choices(department.rooms, room_weights)[0]
    problem = rng.choice(profile.problems)
    where = f"in {room.label}" if room else "for the department"
    issue = SampleIssue(
        id=_uuid(rng),
        department_id=department.id,
        category_id=category.id,
        room_id=room.id if room else None,
        floor_id=room.floor_id if room else None,
        building_id=room.building_id if room else None,
        created_by=rng.choice(department.teacher_ids),
        title=f"{problem} {where}",
        description=f"{problem} {where}. (Sample data, not a real report.)",
        priority=IssuePriority(_weighted(rng, p.PRIORITY_WEIGHTS)),
        created_at=created_at,
    )
    if not category.is_financial:
        return issue
    estimate = profile.material * rng.lognormvariate(0, 0.6)
    return replace(
        issue,
        estimated_cost=_round_up(estimate),
        requested_budget=_round_up(estimate * rng.uniform(1.0, 1.2)),
        justification="Needed for teaching this semester. (Sample data.)",
    )


def _recent_original(
    rng: random.Random, issue: SampleIssue, recent: dict[tuple, SampleIssue]
) -> uuid.UUID | None:
    """An earlier report of the same kind of problem in the same room, if one is close."""
    original = recent.get((issue.room_id, issue.category_id))
    if original is None or issue.created_at - original.created_at > DUPLICATE_WINDOW:
        return None
    # Only some issues have a candidate, so those are picked more often to reach the rate.
    return original.id if rng.random() < p.DUPLICATE_RATE * 4 else None


def generate(
    departments: Sequence[SampleDepartment],
    categories: Sequence[SampleCategory],
    *,
    now: datetime,
    count: int = DEFAULT_COUNT,
    seed: int = DEFAULT_SEED,
) -> list[SampleIssue]:
    """`count` issues in order of creation. The same arguments always give the same result."""
    rng = random.Random(seed)  # noqa: S311 (sample data, not security)
    calendar = _Calendar(now)

    step = (p.SLOWEST - p.FASTEST) / max(len(departments) - 1, 1)
    slowness = [p.FASTEST + step * n for n in range(len(departments))]
    rng.shuffle(slowness)
    room_weights = {}
    for department in departments:
        weights = [(rank + 1) ** -0.7 for rank in range(len(department.rooms))]
        rng.shuffle(weights)  # a few problem rooms in every department
        room_weights[department.id] = weights

    # Bigger departments report more.
    chosen = rng.choices(
        range(len(departments)), [len(d.rooms) ** 1.2 for d in departments], k=count
    )
    kinds = rng.choices(categories, [_profile(c).weight for c in categories], k=count)
    planned = sorted(
        ((calendar.pick(rng, kind), n, kind) for n, kind in zip(chosen, kinds, strict=True)),
        key=lambda item: (item[0], item[1]),
    )

    issues: list[SampleIssue] = []
    recent: dict[tuple, SampleIssue] = {}
    for created_at, n, category in planned:
        department = departments[n]
        issue = _draft(rng, department, room_weights[department.id], category, created_at)
        if issue.room_id is not None:
            issue = replace(issue, duplicate_of_id=_recent_original(rng, issue, recent))
        events = _History(rng, issue, department, slowness[n], now).run()
        if events[-1].new_status != S.DUPLICATE:
            # Not marked as a duplicate yet, so it must not point at another issue.
            issue = replace(issue, duplicate_of_id=None)
            recent[(issue.room_id, issue.category_id)] = issue
        issues.append(replace(issue, events=events))
    return issues
