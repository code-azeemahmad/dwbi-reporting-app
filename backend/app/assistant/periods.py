"""Reading a period such as "last month" or "March 2026" from a sentence."""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
_MONTH = "|".join(MONTHS)
_UNIT_DAYS = {"day": 1, "week": 7}
SUNDAY = 6


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    label: str


def _month(year: int, month: int) -> Period:
    last = calendar.monthrange(year, month)[1]
    label = f"{calendar.month_name[month]} {year}"
    return Period(date(year, month, 1), date(year, month, last), label)


def _year(year: int) -> Period:
    return Period(date(year, 1, 1), date(year, 12, 31), str(year))


def _back(today: date, months: int) -> tuple[int, int]:
    index = today.year * 12 + today.month - 1 - months
    return index // 12, index % 12 + 1


def _week(today: date, back: int) -> Period:
    monday = today - timedelta(days=today.weekday() + 7 * back)
    return Period(monday, monday + timedelta(days=SUNDAY), "last week" if back else "this week")


def _last_n(today: date, count: int, unit: str) -> Period:
    if unit in _UNIT_DAYS:
        start = today - timedelta(days=count * _UNIT_DAYS[unit])
    else:
        year, month = _back(today, count * (12 if unit == "year" else 1))
        start = date(year, month, min(today.day, calendar.monthrange(year, month)[1]))
    return Period(start, today, f"the last {count} {unit}{'' if count == 1 else 's'}")


# The same few periods in Urdu.
_URDU = (
    (r"(پچھلے|گزشتہ|گذشتہ)\s+سال", "last year"),
    (r"(اس|رواں)\s+سال", "this year"),
    (r"(پچھلے|گزشتہ|گذشتہ)\s+(مہینے|ماہ)", "last month"),
    (r"(اس|رواں)\s+(مہینے|ماہ)", "this month"),
    (r"(پچھلے|گزشتہ|گذشتہ)\s+ہفتے", "last week"),
    (r"(اس|رواں)\s+ہفتے", "this week"),
    (r"آج", "today"),
)


@dataclass(frozen=True)
class FoundPeriod:
    period: Period
    words: str  # the part of the sentence it was read from


def find_period(text: str, today: date) -> FoundPeriod | None:
    lowered = text.lower()
    for pattern, english in _URDU:
        lowered = re.sub(pattern, english, lowered)
    found = _find(lowered, today)
    if found is None or found.words.startswith("since"):
        return found
    since = re.search(rf"\bsince\s+(the\s+)?{re.escape(found.words)}", lowered)
    if since is None or found.period.end == today:
        return found
    start = found.period.start
    return FoundPeriod(Period(start, today, f"since {found.period.label}"), since.group(0))


def _find(lowered: str, today: date) -> FoundPeriod | None:

    def found(match: re.Match[str], period: Period) -> FoundPeriod:
        return FoundPeriod(period, match.group(0))

    if m := re.search(rf"\b({_MONTH})\b,?\s+(?:of\s+)?(20\d\d)\b", lowered):
        return found(m, _month(int(m[2]), MONTHS[m[1]]))
    if m := re.search(r"\b(?:last|past|previous)\s+(\d{1,3})\s+(day|week|month|year)s?\b", lowered):
        return found(m, _last_n(today, max(1, int(m[1])), m[2]))
    if m := re.search(r"\b(this|last|previous)\s+(week|month|year)\b", lowered):
        back = 0 if m[1] == "this" else 1
        if m[2] == "week":
            return found(m, _week(today, back))
        if m[2] == "month":
            return found(m, _month(*_back(today, back)))
        return found(m, _year(today.year - back))
    if m := re.search(r"\b(today|yesterday)\b", lowered):
        day = today - timedelta(days=m[1] == "yesterday")
        return found(m, Period(day, day, m[1]))
    if m := re.search(r"\b(20\d\d)\b", lowered):
        return found(m, _year(int(m[1])))
    # "May" is also a verb, so a month without a year needs "in", "during" or "since".
    if m := re.search(rf"\b(in|during|for|since)\s+({_MONTH})\b", lowered):
        month = MONTHS[m[2]]
        period = _month(today.year - (month > today.month), month)
        if m[1] == "since":
            return found(m, Period(period.start, today, f"since {period.label}"))
        return found(m, period)
    return None
