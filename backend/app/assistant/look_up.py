"""What to look up: the model's form and the names found by code, put together."""

import re
from dataclasses import dataclass, field, replace
from math import prod

from app.analytics.explorer import ADMIN_DIMENSIONS, measure_info
from app.analytics.semantic_model import DIMENSIONS, SNAPSHOT_PERIODS, is_snapshot, splits_by
from app.assistant.names import Match, Name, narrowed, of_kind
from app.assistant.periods import Period
from app.assistant.question_form import NONE, QuestionForm
from app.assistant.states import STATES, StateName

MAX_LOOK_UPS = 3
PLACES = {"department", "building", "room"}
# Figures about today.
COUNTED_NOW = {"open", "delayed"}
LIMIT_KINDS = ("department", "building", "room", "category", "room_type", "priority")
# Any split gives the same total, so a question without one uses the first that fits.
_DEFAULT_SPLITS = ("room_type", "priority", "category", "building", "year")
_COUNT = r"\b(how many|number of|count( of)?|total)\b"
# What has members that can be counted, the word for it, and a measure that knows them all.
_COUNTABLE = {
    "building": (r"\bbuildings?\b", "rooms"),
    "department": (r"\bdepartments?\b", "rooms"),
    "vendor": (r"\b(vendors?|contractors?)\b", "repair_jobs"),
}


class TooManyLookUpsError(Exception):
    """The question names more things than are looked up at once."""


@dataclass(frozen=True)
class LookUp:
    """One question to the data, in names that exist. Nothing here is free text."""

    task: str  # "figure", "list_issues", "unsupported", or "members" (how many buildings)
    measure: str
    split_by: str | None = None
    then_by: str | None = None
    limits: tuple[Name, ...] = ()
    period: Period | None = None
    # Only issues in this state; the live list answers, not the warehouse.
    state: StateName | None = None
    lowest: bool = False  # "fewest" instead of "most"

    def limit(self, kind: str) -> Name | None:
        return next((n for n in self.limits if n.kind == kind), None)

    @property
    def rows(self) -> str:
        """The split to ask for. Without one only the total is used."""
        if self.split_by:
            return self.split_by
        return next(d for d in _DEFAULT_SPLITS if splits_by(self.measure, d))


@dataclass(frozen=True)
class Reading:
    """What code found in the question, before any model is asked."""

    matches: list[Match] = field(default_factory=list)
    period: Period | None = None
    period_words: str = ""

    def named(self, kind: str) -> list[Name]:
        names = of_kind(self.matches, kind)  # type: ignore[arg-type]
        if kind != "room":
            return names
        return narrowed(names, self.named("building"), self.named("department"))


def counted_members(question: str) -> str | None:
    """ "How many buildings are there?" counts the members of a split, not a measure."""
    text = question.lower()
    if re.search(r"\b(issue|problem|complaint|report|repair|cost|room|lab|hall)", text):
        return None
    for split, (pattern, _) in _COUNTABLE.items():
        if re.search(_COUNT + r"\s+(of\s+)?((the|different|our|all)\s+)*" + pattern, text):
            return split
    return None


def _model_limits(form: QuestionForm, known: dict[tuple[str, str], Name]) -> list[Name]:
    chosen = (
        ("category", form.category),
        ("room_type", form.room_type),
        ("priority", form.priority),
        ("department", form.department),
    )
    return [known[c] for c in chosen if c in known]


def _base(question: str, form: QuestionForm) -> LookUp:
    if split := counted_members(question):
        return LookUp("members", _COUNTABLE[split][1], split_by=split)
    split_by = form.split_by if form.split_by != NONE else None
    then_by = form.then_by if form.then_by not in (NONE, form.split_by) else None
    return LookUp(form.task, form.measure, split_by or then_by, then_by if split_by else None)


def look_ups(
    question: str, form: QuestionForm, reading: Reading, names: tuple[Name, ...]
) -> list[LookUp]:
    """Names read by code win over the model's. Two rooms or types give two look-ups."""
    base = _base(question, form)
    by_label = {(n.kind, n.label): n for n in names}
    limits = {n.kind: [n] for n in _model_limits(form, by_label)}
    limits |= {kind: found for kind in LIMIT_KINDS if (found := reading.named(kind))}
    if "room" in limits:
        limits.pop("room_type", None)  # "room Lab 1" names a room, not a kind of room
    if base.split_by and len(limits.get(base.split_by, [])) > 1:
        base = replace(base, split_by=None, then_by=None)  # "compare Civil and Physics"
    return [replace(base, limits=c, period=reading.period) for c in _combinations(limits)]


def _combinations(limits: dict[str, list[Name]]) -> list[tuple[Name, ...]]:
    if prod(map(len, limits.values())) > MAX_LOOK_UPS:
        raise TooManyLookUpsError
    found: list[tuple[Name, ...]] = [()]
    for names in limits.values():
        found = [(*c, n) for c in found for n in names]
    return found


def carried_over(previous: LookUp, now: LookUp, *, new_measure: bool) -> list[LookUp]:
    """A follow-up such as "and last year?" keeps what it does not mention."""
    kinds = {n.kind for n in now.limits}
    if kinds & PLACES:
        kinds |= PLACES  # another place, not a place within the one before
    kept: dict[str, list[Name]] = {}
    for name in previous.limits:
        if name.kind not in kinds:
            kept.setdefault(name.kind, []).append(name)
    source = now if new_measure else previous
    split_by, then_by = (
        (now.split_by, now.then_by) if now.split_by else (previous.split_by, previous.then_by)
    )
    if split_by in kinds and now.split_by is None:
        split_by, then_by = then_by, None  # "issues by building", "and in CS Labs?"
    whole = LookUp(
        task=source.task,
        measure=source.measure,
        split_by=split_by,
        then_by=then_by,
        period=now.period or previous.period,
        state=source.state,
        lowest=source.lowest or now.lowest,
    )
    return [replace(whole, limits=(*c, *now.limits)) for c in _combinations(kept)]


def not_in_the_data(look_up: LookUp, *, by_report_date: bool) -> str | None:
    """Limits that the data cannot apply. They must not be shown as if they were."""
    kinds = {n.kind for n in look_up.limits}
    if look_up.measure == "rooms" and look_up.task != "list_issues":
        if look_up.period:
            return "I only know how many rooms there are today, not in an earlier period."
        if kinds & {"category", "priority"}:
            return "Rooms have no problem type or priority. Ask about the issues instead."
    if look_up.split_by in kinds:
        label = DIMENSIONS[str(look_up.split_by)].label.lower()
        return f"To compare, ask for every {label}, or name two of them."
    now = STATES[look_up.state].only_now if look_up.state else look_up.measure in COUNTED_NOW
    if look_up.period and now and not by_report_date:
        return (
            "I can only say how this is today. For an earlier time, ask for the backlog per week,"
            ' or for issues "reported in" a period.'
        )
    return None


def impossible(look_up: LookUp, *, admin: bool) -> str | None:
    """Why the data cannot answer this, for the reader and for the model; None when it can."""
    if look_up.task in ("list_issues", "unsupported"):
        return None
    label = measure_info(look_up.measure).label
    splits = [s for s in (look_up.split_by, look_up.then_by) if s]
    for split in splits:
        if split in ADMIN_DIMENSIONS and not admin:
            return "Only an administrator can compare departments."
        if not splits_by(look_up.measure, split):
            return f'"{label}" cannot be compared by {DIMENSIONS[split].label.lower()}.'
    if is_snapshot(look_up.measure) and not set(splits) & set(SNAPSHOT_PERIODS):
        return f'"{label}" needs to be split by week or day.'
    if len(splits) == 2 and all(DIMENSIONS[s].is_time for s in splits):
        return "Only one of the two comparisons can be a period."
    return None
