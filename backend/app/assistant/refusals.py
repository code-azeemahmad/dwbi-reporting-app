"""Questions that would get a wrong answer, because a part of them cannot be looked up.

A word the assistant cannot act on must not be dropped quietly: "issues that are not critical"
would count the critical ones. Each of these is answered with what can be asked instead.
"""

import re
from datetime import date

from app.assistant.periods import MONTHS, find_period

_FIXED = r"(fixed|resolved|solved|repaired|completed)"
# The one negation the rules know: these issues are the open ones.
_KNOWN_NOT = re.compile(rf"\bnot (yet )?(been )?{_FIXED}( yet)?\b")
_NOT = (
    r"\b(not|non|never|neither|nor|nahi|nahin|without|except|excluding|excluded?|ignoring"
    r"|besides|other than|apart from|rather than)\b|\bno\b(?!\.?\s*\d)|نہیں|بغیر|سوا"
)
_MONTH = "|".join(MONTHS)
_MOMENT = rf"(20\d\d|({_MONTH})\b|last\b|this\b|today\b|yesterday\b|\d)"
_TIME_LEFT = (
    rf"\b(before|after|until|till|between)\s+(the\s+)?(\w+\s+(of\s+)?)?{_MOMENT}"
    r"|\b(quarters?|quarterly|q[1-4]|semesters?|terms?|fortnights?|weekends?)\b"
    r"|\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b|\bdecades?\b"
)
_DAY_OF_MONTH = (
    rf"\b\d{{1,2}}(st|nd|rd|th)?\s+(of\s+)?({_MONTH})\b|\b({_MONTH})\s+\d{{1,2}}\b(?!\d)"
)
_PLACES = r"(rooms?|class ?rooms?|labs?|halls?|theat(er|re)s?|buildings?|departments?|vendors?)"
_HAVING = (
    rf"\b(how many|number of)\s+(\w+\s+){{0,2}}{_PLACES}\s+(\w+\s+)?"
    r"(have|has|had|with|need\w*)\b"
)

NEGATION = (
    "I cannot leave things out or count what is missing. Ask for what you do want to see, for"
    ' example "issues by priority".'
)
TIME = (
    "I can use one period at a time: a year, a month, the last few days, weeks, months or years,"
    ' or "since March 2026". To compare periods, ask for each month or each year.'
)
FLOOR = "I have no figures by floor. Try the building or the room."
HAVING = (
    "I can count rooms or issues, but not the places that have some. Ask, for example, which"
    " rooms have the most issues."
)
THRESHOLD = "I cannot filter by an amount. Ask for a ranking, and the chart shows each value."
LATE_BUT_DONE = (
    "I cannot count issues that were finished late. Ask what percentage is resolved on time."
)


def _without(text: str, part: str) -> str:
    return text.replace(part, " ", 1) if part else text


def why_not(text: str, without_names: str, period_words: str, today: date) -> str | None:
    """Why the question cannot be answered as it was asked; None when nothing speaks against it.

    `without_names` is the question without the places and problem types found in it.
    """
    plain = _KNOWN_NOT.sub(" ", text)
    if re.search(_NOT, plain):
        return NEGATION
    rest = _without(text, period_words)
    another = find_period(rest, today) is not None or re.search(rf"\b({_MONTH})\b", rest)
    if period_words and another:
        return TIME
    unread = r"\bsince\b"  # with a day it is not known
    if re.search(unread, rest) or re.search(rf"{_TIME_LEFT}|{_DAY_OF_MONTH}", text):
        return TIME
    if re.search(r"\bfloors?\b", without_names):
        return FLOOR
    if re.search(_HAVING, text):
        return HAVING
    if re.search(r"\b(more|less|fewer|greater|higher|lower) than\b|\bat (least|most)\b", text):
        return THRESHOLD
    done = re.search(rf"\b({_FIXED}|closed)\b", re.sub(rf"\bto be {_FIXED}\b", " ", plain))
    if done and re.search(r"\b(late|delay(ed)?|overdue)\b", plain):
        return LATE_BUT_DONE
    return None
