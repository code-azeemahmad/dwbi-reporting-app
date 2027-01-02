"""Names and periods are read from a sentence by code, without a model."""

from datetime import date

import pytest

from app.assistant.names import Name, NameIndex, narrowed, of_kind
from app.assistant.periods import find_period
from app.assistant.text import is_english, plain, words
from app.assistant.urdu import in_english

TODAY = date(2027, 1, 2)

INDEX = NameIndex(
    [
        Name("department", "cs", "Computer Science Department", code="CSE"),
        Name("department", "ce", "Computer Engineering Department"),
        Name("department", "civ", "Civil Engineering Department", code="CIV"),
        Name("department", "mth", "Mathematics (Maths) Department"),
        Name("building", "labs", "CS Labs", department="cs"),
        Name("building", "theatres", "CS Lecture Theatres", department="cs"),
        Name("room", "n1", "N1", parent="theatres", department="cs"),
        Name("room", "n4", "N4", parent="theatres", department="cs"),
        Name("room", "n12", "N12", parent="theatres", department="cs"),
        Name("room", "lab1", "Lab 1", parent="labs", department="cs"),
        Name("room", "101a", "101", parent="annex", department="civ"),
        Name("room", "101b", "101", parent="main", department="mth"),
        Name("room_type", "Lab", "Lab", also=("laboratory",)),
        Name("room_type", "Classroom", "Classroom", also=("class room",)),
        Name("category", "w", "Wiring / Electrical"),
    ]
)


def found(text: str) -> list[str]:
    return [m.name.id for m in INDEX.find(text)]


@pytest.mark.parametrize("said", ["N4", "n 4", "N-4", "room N four", "n4."])
def test_a_room_is_recognised_however_it_is_said(said: str) -> None:
    assert found(f"The light in {said}") == ["n4"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("N12 is dark", ["n12"]),  # not N1
        ("Lab 1 is dirty", ["lab1"]),  # not every lab
        ("how many labs", ["Lab"]),
        ("how many laboratories", ["Lab"]),
        ("number of class rooms", ["Classroom"]),
        ("building is CS labs", ["labs"]),
        ("computer science issues", ["cs"]),
        ("civil issues", ["civ"]),
        ("computer issues", []),  # could be either department
        ("maths department", ["mth"]),
        ("electrical problems", ["w"]),
        ("issues in CSE", ["cs"]),
        ("which one is worst", []),
    ],
)
def test_names_in_sentences(text: str, expected: list[str]) -> None:
    assert found(text) == expected


def test_the_same_room_number_is_told_apart_by_its_department() -> None:
    matches = INDEX.find("room 101 in the civil department")
    rooms = of_kind(matches, "room")
    assert len(rooms) == 2
    chosen = narrowed(rooms, of_kind(matches, "building"), of_kind(matches, "department"))
    assert [r.id for r in chosen] == ["101a"]


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("issues this month", date(2027, 1, 1), date(2027, 1, 31)),
        ("issues last month", date(2026, 12, 1), date(2026, 12, 31)),
        ("cost last year", date(2026, 1, 1), date(2026, 12, 31)),
        ("cost in 2025", date(2025, 1, 1), date(2025, 12, 31)),
        ("issues in March 2026", date(2026, 3, 1), date(2026, 3, 31)),
        ("issues in March", date(2026, 3, 1), date(2026, 3, 31)),
        ("issues since October", date(2026, 10, 1), TODAY),
        ("in the last 30 days", date(2026, 12, 3), TODAY),
        ("past 2 months", date(2026, 11, 2), TODAY),
        ("last week", date(2026, 12, 21), date(2026, 12, 27)),
        ("yesterday", date(2027, 1, 1), date(2027, 1, 1)),
        ("پچھلے سال کتنے مسائل", date(2026, 1, 1), date(2026, 12, 31)),
    ],
)
def test_periods(text: str, start: date, end: date) -> None:
    result = find_period(text, TODAY)
    assert result is not None
    assert (result.period.start, result.period.end) == (start, end)


@pytest.mark.parametrize("text", ["How many rooms?", "May I see the issues?"])
def test_no_period(text: str) -> None:
    assert find_period(text, TODAY) is None


def test_words_and_language() -> None:
    assert words("Chairs, N04 & Facilities") == ["chair", "n", "4", "facility"]
    assert words("کمرہ ۴") == ["کمرہ", "4"]
    assert is_english("How many rooms in CS?")
    assert not is_english("کتنے کمرے ہیں؟")


@pytest.mark.parametrize(
    ("said", "meant"),
    [
        ("کل کتنے کلاس روم ہیں؟", "total how many classroom is ?"),
        ("Kitne issues abhi open hain?", "how many issues now open is ?"),
        ("Kis building mein sab se zyada masle hain?", "which building in most issues is ?"),
        ("پچھلے سال مرمت پر کتنا خرچ ہوا؟", "last year repair on how much cost is ?"),
    ],
)
def test_everyday_urdu(said: str, meant: str) -> None:
    assert in_english(said) == meant


@pytest.mark.parametrize("said", ["Main report for N4", "شاعری سنائیں", "Which labs?"])
def test_other_sentences_stay_as_they_are(said: str) -> None:
    assert in_english(said) == said


@pytest.mark.parametrize(
    ("text", "start", "label"),
    [
        ("since 2025", date(2025, 1, 1), "since 2025"),
        ("since March 2026", date(2026, 3, 1), "since March 2026"),
        ("since last month", date(2026, 12, 1), "since December 2026"),
    ],
)
def test_since_reaches_until_today(text: str, start: date, label: str) -> None:
    found = find_period(f"issues {text}", date(2027, 1, 2))
    assert found is not None and found.words == text.lower()
    assert (found.period.start, found.period.end) == (start, date(2027, 1, 2))
    assert found.period.label == label


def test_numbers_of_days_and_months_can_be_words() -> None:
    assert plain("the last three months, one room") == "the last 3 months, one room"
    assert in_english("pichle teen mahine mein kitne masle?").startswith("last 3 month")


def test_other_is_not_a_type_of_problem_by_itself() -> None:
    index = NameIndex([Name("category", "o", "Other")])
    assert index.find("Compare it with other buildings") == []
    assert [m.name.id for m in index.find("How many other problems?")] == ["o"]
