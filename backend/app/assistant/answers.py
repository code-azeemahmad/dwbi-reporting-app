"""Sentences around the figures. Every number comes from a query result, never from a model."""

from app.analytics.explorer import measure_info
from app.analytics.semantic_model import DIMENSIONS, is_snapshot
from app.assistant.look_up import LookUp
from app.assistant.names import Name
from app.assistant.periods import Period
from app.schemas.analytics import ExploreResult, ExploreRow, Number
from app.schemas.assistant import Understood

NOTHING = "There is nothing in the data for this question."
MAX_TIES = 3

# {n} is the figure; the second form is for exactly one.
_COUNTED = {
    "issues": ("{n} issues were reported", "1 issue was reported"),
    "open": ("{n} issues are open", "1 issue is open"),
    "delayed": ("{n} issues are delayed", "1 issue is delayed"),
    "resolved_in_period": ("{n} issues were resolved", "1 issue was resolved"),
    "repair_jobs": ("There were {n} repair jobs", "There was 1 repair job"),
    "rooms": ("There are {n} rooms", "There is 1 room"),
}
_LIMIT_LABELS = {
    "department": "Department",
    "building": "Building",
    "room": "Room",
    "category": "Problem",
    "room_type": "Room type",
    "priority": "Priority",
}


def figure(value: Number | None, unit: str) -> str:
    if value is None:
        return "no data"
    match unit:
        case "currency":
            return f"Rs {value:,.0f}"
        case "percent":
            return f"{value:.0f}%"
        case "days":
            return f"{value:,.1f} days"
        case "ratio":
            return f"{value:,.1f}"
        case _:
            return f"{value:,.0f}"


def _listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _in_period(period: Period | None) -> str:
    if period is None:
        return ""
    needs_in = period.label[0].isdigit() or period.label[0].isupper()
    needs_in = needs_in or period.label.startswith("the last")
    return f" in {period.label}" if needs_in else f" {period.label}"


def _where(limits: tuple[Name, ...], *, skip: tuple[str, ...] = ()) -> str:
    """ " in CS Labs (Plumbing, critical priority)" """
    places = [n.label for n in limits if n.kind in ("room", "building", "department")]
    about = [
        f"{n.label.lower()} priority" if n.kind == "priority" else n.label
        for n in limits
        if n.kind in ("category", "room_type", "priority") and n.kind not in skip
    ]
    text = f" in {', '.join(places)}" if places else ""
    return text + (f" ({', '.join(about)})" if about else "")


def _total_sentence(look_up: LookUp, result: ExploreResult) -> str:
    value, measure = result.total, look_up.measure
    skip: tuple[str, ...] = ()
    if value is None:
        return NOTHING
    if measure in _COUNTED:
        many, one = _COUNTED[measure]
        none = measure == "rooms" and value == 0
        text = one if value == 1 else many.format(n="no" if none else figure(value, "count"))
        kind = look_up.limit("room_type")
        if measure == "rooms" and kind is not None:
            skip = ("room_type",)
            noun = kind.label.lower()
            text = text.replace("rooms", f"{noun}s").replace("1 room", f"1 {noun}")
    else:
        info = measure_info(measure)
        text = f"{info.label}: {figure(value, info.unit)}"
    return f"{text}{_where(look_up.limits, skip=skip)}{_in_period(look_up.period)}."


def _ranked(result: ExploreResult, *, lowest: bool) -> list[ExploreRow]:
    """The leading rows; more than one when they are level."""
    known = [r for r in result.rows if r.total is not None and r.key is not None]
    if not known:
        return []
    best = (min if lowest else max)(r.total for r in known)
    return [r for r in known if r.total == best]


def _split_sentence(look_up: LookUp, result: ExploreResult) -> str:
    info = result.measure
    after = f"{_where(look_up.limits)}{_in_period(look_up.period)}"
    if is_snapshot(look_up.measure):
        last = result.rows[-1] if result.rows and result.column_dimension is None else None
        if last is None:
            return f"{info.label}{after}."
        return f"{info.label}{after}: {figure(last.total, info.unit)} on {last.label}."
    leaders = _ranked(result, lowest=look_up.lowest)
    if not leaders:
        return NOTHING
    extreme = {(True, True): "fewest", (True, False): "most", (False, True): "lowest"}.get(
        (info.unit == "count", look_up.lowest), "highest"
    )
    value = figure(leaders[0].total, info.unit)
    if len(leaders) > MAX_TIES:
        return f"{info.label}{after}: {len(leaders)} are level with the {extreme}, {value}."
    who = _listed([r.label for r in leaders])
    return f"{info.label}{after}: {who} {'has' if len(leaders) == 1 else 'have'} the {extreme}, {value}."  # noqa: E501


def sentence(look_up: LookUp, result: ExploreResult) -> str:
    if look_up.task == "members":
        label = DIMENSIONS[look_up.rows].label.lower()
        known = sum(r.key is not None for r in result.rows)
        count = known if known < len(result.rows) else result.row_count
        verb, plural = ("is", "") if count == 1 else ("are", "s")
        return f"There {verb} {count:,} {label}{plural}{_where(look_up.limits)}."
    if look_up.split_by is None:
        return _total_sentence(look_up, result)
    return _split_sentence(look_up, result)


def issues_sentence(look_up: LookUp, total: int, kind: str, *, by_report_date: bool) -> str:
    words = f"{kind} issue".strip()
    found = f"{total:,} {words}{'' if total == 1 else 's'}"
    reported = " reported" if look_up.period and by_report_date else ""
    return f"{found}{_where(look_up.limits)}{reported}{_in_period(look_up.period)}."


def understood(look_up: LookUp, listed: str | None = None) -> list[Understood]:
    """The question as it was read, so that a misreading can be seen."""
    if listed is not None:
        shown = [Understood(label="List", value=f"{listed} issues".strip().capitalize())]
    elif look_up.task == "members":
        shown = [Understood(label="Count", value=f"{DIMENSIONS[look_up.rows].label}s")]
    else:
        shown = [Understood(label="Figure", value=measure_info(look_up.measure).label)]
        for split in (look_up.split_by, look_up.then_by):
            if split:
                shown.append(Understood(label="Split by", value=DIMENSIONS[split].label))
    shown += [Understood(label=_LIMIT_LABELS[n.kind], value=n.label) for n in look_up.limits]
    if look_up.period is not None:
        shown.append(Understood(label="Period", value=look_up.period.label))
    return shown
