"""What the words of a question leave open (ADR-025).

Small models misread about half of all questions when they are free to choose. So the plain
words decide first: "how much" cannot be about the number of rooms. The model is asked only what
is still open, and not at all when nothing is. The rules know English; for other languages the
model has the whole choice.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.analytics.explorer import ADMIN_DIMENSIONS, EXPLORER_MEASURES
from app.analytics.semantic_model import DIMENSIONS
from app.assistant.look_up import Reading, counted_members
from app.assistant.names import Name
from app.assistant.question_form import NONE, PRIORITIES, Choices
from app.assistant.states import find_state
from app.assistant.text import is_english, words

ALL_MEASURES = tuple(EXPLORER_MEASURES)
TASKS = ("figure", "list_issues", "unsupported")

_COSTS = frozenset({"repair_cost", "labour_cost", "material_cost", "avg_repair_cost"})
_DURATIONS = frozenset(
    {"avg_resolution_days", "median_resolution_days", "days_waiting", "days_review"}
    | {"days_approved", "days_repair", "days_closing"}
)
_OPEN = frozenset({"open", "open_at_date"})
_DELAYED = frozenset({"delayed", "delayed_at_date"})
_ROOM = r"\b(rooms?|class ?rooms?|labs?|laborator(y|ies)|theat(er|re)s?|halls?)\b"
_ISSUE = r"\b(issues?|problems?|troubles?|complaints?|reports?|reported|faults?)\b"
_REPAIR = r"\b(repair(s|ed|ing)?|fix(ed|es|ing)?|jobs?|work orders?|maintenance)\b"
_SUBJECT = rf"{_ROOM}|{_ISSUE}|{_REPAIR}|\b(buildings?|vendors?|contractors?|backlog)\b"
_HOW_MANY = r"\b(how many|number of|count( of)?|total)\b"
_TIME = (
    r"\b(how long|how (quick|fast|slow)\w*|average time|median|days to|time to|time does|speed)\b"
)
_COST = r"\b(costs?|spen[dt]|spending|expens\w*|cheap\w*|money|rupees|paid|price|budget)\b"
_SHARE = r"\b(percent\w*|share|rate|proportion)\b"
_BACKLOG = r"\b(backlog|over time|trend|weekly|each week|per week|by week|daily|each day|per day)\b"


@dataclass(frozen=True)
class Rule:
    """A question that says `says` is about one of `measures`."""

    says: str
    measures: frozenset[str]
    unless: str | None = None

    def applies(self, text: str) -> bool:
        if not re.search(self.says, text):
            return False
        return self.unless is None or not re.search(self.unless, text)


# The first rule that applies counts most; later ones narrow it further where they agree.
_RULES = (
    Rule(r"\blabou?r\b|\bwages?\b", frozenset({"labour_cost"})),
    Rule(r"\bmaterials?\b", frozenset({"material_cost"})),
    Rule(
        rf"\b(average|mean|typical)\b.*{_COST}|{_COST}.*\bper (job|repair)\b",
        frozenset({"avg_repair_cost"}),
    ),
    Rule(_COST, _COSTS),
    Rule(r"\bon[ -]time\b", frozenset({"on_time_pct"})),
    Rule(r"\bre-?open\w*", frozenset({"reopened_pct"})),
    Rule(rf"{_SHARE}.*\breject|\breject.*{_SHARE}", frozenset({"rejected_pct"})),
    Rule(_TIME, _DURATIONS),
    Rule(r"\bper (class ?)?room\b|\bfor (their|its) size\b", frozenset({"issues_per_room"})),
    Rule(r"\b(delay(ed|s)?|overdue|late|behind)\b", _DELAYED),
    Rule(
        r"\b(open|pending|unresolved|unsolved|outstanding|backlog|remaining)\b"
        r"|\bnot (yet )?(been )?(fixed|resolved|solved|repaired)\b"
        r"|\bto be (fixed|resolved|solved|repaired)\b",
        _OPEN,
    ),
    Rule(r"\b(repair jobs?|work orders?)\b", frozenset({"repair_jobs"})),
    Rule(r"\b(resolved?|fix(ed)?|solved?|completed)\b", frozenset({"resolved_in_period"})),
    Rule(rf"{_HOW_MANY}[\w\s]{{0,30}}{_ROOM}", frozenset({"rooms"}), unless=_ISSUE),
    Rule(r"\brepairs?\b", frozenset({"repair_jobs", "resolved_in_period"})),
    Rule(_ISSUE, frozenset({"issues"})),
    Rule(_ROOM, frozenset({"rooms"})),
)
# Of several that remain, these need a word of their own.
_NEEDS = {
    "labour_cost": r"labou?r|wage",
    "material_cost": r"material",
    "avg_repair_cost": r"average|mean|typical|per (job|repair)",
    "median_resolution_days": r"median",
    "days_waiting": r"wait|look",
    "days_review": r"review",
    "days_approved": r"approv|start",
    "days_repair": r"repair|work",
    "days_closing": r"clos\w+ after|(resolved|fixed|repaired) to closed|to confirm",
    "open_at_date": _BACKLOG,
    "delayed_at_date": _BACKLOG,
}
_SPLITS = {
    "month": r"months?",
    "year": r"years?",
    "week": r"weeks?",
    "day": r"days?",
    "season": r"seasons?",
    "building": r"buildings?",
    "department": r"departments?",
    "room_type": r"(types?|kinds?) of rooms?|rooms? types?",
    "room": r"(class ?)?rooms?|labs?",
    "vendor": r"vendors?|contractors?",
    "category": r"(types?|kinds?) of (problems?|issues?|troubles?)|(problem|issue) types?"
    r"|categor(y|ies)|problems?",
    "priority": r"priorit(y|ies)",
    "status": r"status(es)?",
}
_ASKS_SPLIT = (
    r"\b(by|per|each|every|which|what|across|and)\s+((is|are|was|were)\s+)?"
    r"(the\s+|all\s+|other\s+)?(\w+est\s+)?"
)
_TREND = r"\b(trend|over time|going (up|down)|increas\w+|decreas\w+|rising|falling|getting worse)\b"
_MAY_SPLIT = (
    r"\b(which|where|who|each|every|per|by|compar\w*|across|trend|over time|versus|vs|between"
    r"|breakdown|most|least|worst|best)\b"
)
# "Cost per job" is a measure of its own, not a comparison of jobs.
_RATES = re.compile(r"\bper (job|repair|(class ?)?room)\b")
_ADVERBS = {"monthly": "month", "yearly": "year", "annual": "year", "weekly": "week"}
_ADVERBS |= {"annually": "year", "daily": "day"}
_TROUBLE = (
    r"\b(broken|damaged?|leak\w*|fault\w*|block\w*|dirty|missing|crack\w*|drip\w*|burnt|dead"
    r"|flicker\w*|loose|stuck|out of order)\b"
)
_LISTS = (
    r"^\s*(please\s+)?(can you\s+)?(show|list|display|give|find|get|see)\b"
    rf"|^\s*(which|what)( are)?( the)?( \w+)? {_ISSUE}\s+(are|is|have|has|in)\b"
)


def _splits_in(text: str) -> list[str]:
    """The comparisons asked for in so many words, in the order they were said."""
    found = {text.index(word): split for word, split in _ADVERBS.items() if word in text.split()}
    if m := re.search(r"\brooms? by (type|kind)\b", text):
        found[m.start()] = "room_type"
    for split, pattern in _SPLITS.items():
        for m in re.finditer(_ASKS_SPLIT + rf"({pattern})\b", text):
            # "which rooms types" also matches "which rooms": the longer reading is meant.
            other = found.get(m.start())
            if other is None or len(pattern) > len(_SPLITS.get(other, "")):
                found[m.start()] = split
    return list(dict.fromkeys(found[at] for at in sorted(found)))


def _measures_in(text: str) -> tuple[str, ...]:
    allowed: frozenset[str] = frozenset()
    for rule in _RULES:
        if rule.applies(text):
            allowed = (allowed & rule.measures) or allowed or rule.measures
    if not allowed:
        return ALL_MEASURES
    fitting = [m for m in allowed if m not in _NEEDS or re.search(_NEEDS[m], text)]
    specific = [m for m in fitting if m in _NEEDS]
    chosen = set(specific or fitting or allowed)
    return tuple(m for m in ALL_MEASURES if m in chosen)


def _tasks_in(text: str, splits: list[str]) -> tuple[str, ...]:
    counts = re.search(rf"{_HOW_MANY}|\b(average|percent\w*|trend|{_COST})\b", text)
    lists = re.search(_LISTS, text) and re.search(_ISSUE, text)
    return ("list_issues",) if lists and not counts and not splits else ("figure",)


def _of_kind(names: Iterable[Name], kind: str) -> tuple[str, ...]:
    return tuple(sorted({n.label for n in names if n.kind == kind}))


def whole_choice(names: tuple[Name, ...], *, admin: bool) -> Choices:
    return Choices(
        task=TASKS,
        measure=ALL_MEASURES,
        split_by=(NONE, *(d for d in DIMENSIONS if admin or d not in ADMIN_DIMENSIONS)),
        category=(NONE, *_of_kind(names, "category")),
        room_type=(NONE, *_of_kind(names, "room_type")),
        priority=(NONE, *PRIORITIES),
        department=(NONE, *_of_kind(names, "department")) if admin else (NONE,),
    )


def choices_for(
    question: str, reading: Reading, names: tuple[Name, ...], *, admin: bool
) -> Choices:
    """What the model may still choose, field by field. One option means: already decided."""
    everything = whole_choice(names, admin=admin)
    if counted_members(question):
        return Choices()
    if not is_english(question):
        return everything.without_read(reading)
    text = question.lower()
    splits = _splits_in(text)
    tasks = _tasks_in(text, splits)
    if not has_subject(question):
        # "How many broken bulbs?" is about issues if the model knows the type of problem, and
        # about nothing there is data for if it does not.
        return Choices(category=everything.category).without_read(reading)
    if not splits and re.search(_TREND, text):
        splits = ["month"]
    split_options = (splits[0],) if splits else (NONE,)
    if not splits and tasks == ("figure",) and re.search(_MAY_SPLIT, _RATES.sub("", text)):
        split_options = everything.split_by
    unknown = unused_words(question, reading)
    return Choices(
        task=tasks,
        measure=_measures_in(text),
        split_by=split_options,
        then_by=splits[1] if len(splits) > 1 else NONE,
        # Only a word nobody recognised can still point to a type of problem ("bulbs").
        category=everything.category if unknown else (NONE,),
    ).without_read(reading)


def has_subject(question: str) -> bool:
    """Whether the question is about anything there is data for, as far as words can tell."""
    return not is_english(question) or bool(
        re.search(rf"{_SUBJECT}|{_COST}|{_BACKLOG}", question.lower())
        or any(rule.applies(question.lower()) for rule in _RULES)
        or find_state(question.lower(), has_period=False)
    )


def without_names(question: str, reading: Reading) -> str:
    """ "and in the labs?" names a kind of room; it does not ask for the number of rooms."""
    used = {i for m in reading.matches for i in range(m.start, m.end)}
    return " ".join(w for i, w in enumerate(words(question)) if i not in used)


def mentions_measure(question: str, reading: Reading) -> bool:
    """Whether a follow-up asks for something else than the question before it."""
    rest = without_names(question, reading)
    return bool(
        any(rule.applies(rest) for rule in _RULES)
        or find_state(rest, has_period=reading.period is not None)
    )


def asks_what_exists(question: str) -> bool:
    """ "How many chairs do we have?" is about furniture, not about reports of broken chairs."""
    text = question.lower()
    exists = re.search(r"\bdo(es)?\b.*\b(have|own)\b|\bare there\b|\bexists?\b", text)
    return bool(exists) and not re.search(_TROUBLE, text)


def asks_for_lowest(question: str) -> bool:
    return bool(re.search(r"\b(least|fewest|lowest|cheapest|fastest|quickest)\b", question.lower()))


# Words that carry no meaning of their own here. Any other word that was not used is shown to
# the reader, so that a question is never quietly answered without a part of it.
FAMILIAR = frozenset(
    words(
        """a an the of in on at to for from by per with and or is are was were be been do does did
        have has had there how many much what which who when where why show list give tell me us we
        our you i my it its this that these those all any each every total number count sum only
        overall currently now today so far still yet please can could would need want get find see
        most least fewest highest lowest worst best more less than top bottom first average mean
        median typical long time times day days week weeks month months year years last past just
        previous since during between until monthly yearly weekly annual daily trend over compare
        compared comparison across versus breakdown issue issues problem problems complaint
        complaints report reports reported fault faults repair repairs repaired fix fixed fixing
        resolve resolved solve solved resolution open opened pending unresolved unsolved
        outstanding remaining overdue delayed delay delays late behind reopened reopen rejected
        reject cost costs spend spent spending expensive cheap cheapest money rupees paid price
        budget labour labor material materials wages job jobs work order orders maintenance room
        rooms building buildings department
        departments university campus category categories type types kind kinds priority
        status vendor vendors contractor contractors backlog review percent percentage share rate
        size season seasons date level happen happened come take takes taken make made not no also
        about exist up out their they display everything quick quickly fast fastest slow slowest
        being getting gets went waiting wait start started closed close new submitted progress
        sent duplicate duplicates approved under well good bad right moment going
        busiest worse trouble troubles comes gives often"""
    )
)


def unused_words(question: str, reading: Reading) -> list[str]:
    """Words of the question that neither a name, a period nor a rule accounts for."""
    if not is_english(question):
        return []
    used = {i for m in reading.matches for i in range(m.start, m.end)}
    known = FAMILIAR | set(words(reading.period_words))
    rest = (w for i, w in enumerate(words(question)) if i not in used and w not in known)
    return list(dict.fromkeys(w for w in rest if len(w) > 2))
