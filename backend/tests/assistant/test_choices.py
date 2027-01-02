"""What the words of a question decide, and what they leave to the model."""

from datetime import date

import pytest

from app.assistant.choices import (
    ALL_MEASURES,
    TASKS,
    choices_for,
    mentions_measure,
    unused_words,
    without_names,
)
from app.assistant.look_up import Reading
from app.assistant.names import Name, NameIndex
from app.assistant.periods import find_period
from app.assistant.question_form import Choices
from app.assistant.refusals import (
    FLOOR,
    HAVING,
    LATE_BUT_DONE,
    NEGATION,
    THRESHOLD,
    TIME,
    why_not,
)
from app.assistant.text import plain
from app.assistant.urdu import in_english
from app.services.assistant_names import examples

NAMES = NameIndex(
    [
        Name("category", "Plumbing", "Plumbing"),
        Name("category", "Lighting", "Lighting"),
        Name("room_type", "Lab", "Lab", also=("labs",)),
        Name("department", "PHY", "Physics", code="PHY"),
    ]
)


def read(question: str) -> Reading:
    found = find_period(question, date(2027, 1, 2))
    return Reading(NAMES.find(question), found and found.period, found.words if found else "")


def choices(question: str, *, admin: bool = True) -> Choices:
    return choices_for(question, read(question), NAMES.names, admin=admin)


@pytest.mark.parametrize(
    ("question", "measure", "split"),
    [
        ("How many issues were reported this year?", "issues", "none"),
        ("Which building has the most problems?", "issues", "building"),
        ("How much did repairs cost each month?", "repair_cost", "month"),
        ("Monthly labour cost", "labour_cost", "month"),
        ("How much was spent on materials by each vendor?", "material_cost", "vendor"),
        ("Average cost per job", "avg_repair_cost", "none"),
        ("How many issues are still open?", "open", "none"),
        ("Backlog per week", "open_at_date", "week"),
        ("Which departments have overdue issues?", "delayed", "department"),
        ("How many issues were fixed last month?", "resolved_in_period", "none"),
        ("How many rooms are there?", "rooms", "none"),
        ("Compare rooms by type", "rooms", "room_type"),
        ("How many repair jobs were there?", "repair_jobs", "none"),
        ("What share of issues is reopened?", "reopened_pct", "none"),
        ("What percentage of reports is rejected?", "rejected_pct", "none"),
        ("Is the number of complaints going up?", "issues", "month"),
        ("What is the busiest month for complaints?", "issues", "month"),
        ("How many issues are waiting to be fixed?", "open", "none"),
        ("Average number of days to close an issue", "avg_resolution_days", "none"),
        ("Which kind of trouble comes up most often?", "issues", "category"),
        ("Which building gives the most trouble?", "issues", "building"),
    ],
)
def test_plain_words_decide(question: str, measure: str, split: str) -> None:
    found = choices(question)
    assert (found.measure, found.split_by, found.task) == ((measure,), (split,), ("figure",))


def test_two_comparisons_in_the_order_they_were_said() -> None:
    found = choices("Issues by building and month")
    assert (found.split_by, found.then_by) == (("building",), "month")


def test_listing_or_counting() -> None:
    assert choices("Show me the open issues").task == ("list_issues",)
    assert choices("Show me how many issues are open").task == ("figure",)


def test_what_the_words_leave_open_is_asked() -> None:
    assert set(choices("What do we spend the most on?").open_fields) == {"split_by"}
    assert set(choices("How many bulb complaints were there?").open_fields) == {"category"}


def test_names_that_were_read_are_not_asked_for() -> None:
    assert "category" not in choices("How many broken plumbing things?").open_fields


def test_without_a_subject_only_the_type_of_problem_is_asked() -> None:
    assert set(choices("What is the capital of France?").open_fields) == {"category"}


def test_other_languages_are_left_to_the_model() -> None:
    found = choices("کیا چھت ٹپک رہی ہے؟")
    assert found.task == TASKS and found.measure == ALL_MEASURES


def test_only_administrators_can_compare_departments() -> None:
    question = "What do we spend the most on?"
    assert "department" in choices(question).split_by
    assert "department" not in choices(question, admin=False).split_by
    assert choices("کیا چھت ٹپک رہی ہے؟", admin=False).department == ("none",)


def test_unused_words() -> None:
    question = "How many plumbing issues about projectors were reported last month?"
    assert unused_words(question, read(question)) == ["projector"]


def test_examples_come_from_the_description_of_a_category() -> None:
    assert examples("Desks, chairs, boards and cabinets") == (
        "Desks",
        "chairs",
        "boards",
        "cabinets",
    )
    assert examples("Anything not covered above") == ()
    assert examples("Walls and floors") == ("Walls",)
    assert examples("Budget or purchase requests") == ("purchase requests",)
    assert examples(None) == ()


def refusal(said: str) -> str | None:
    question = plain(in_english(said))
    found = read(question)
    text = question.lower()
    return why_not(text, without_names(text, found), found.period_words, date(2027, 1, 2))


@pytest.mark.parametrize(
    ("question", "reason"),
    [
        ("How many issues are not critical?", NEGATION),
        ("How many non-critical issues are there?", NEGATION),
        ("How many issues excluding plumbing?", NEGATION),
        ("Show me issues that aren't closed", NEGATION),
        ("How many complaints were never fixed?", NEGATION),
        ("Which rooms have no issues?", NEGATION),
        ("How many issues before 2026?", TIME),
        ("Issues in Q1 2026", TIME),
        ("How many issues last quarter?", TIME),
        ("Issues between January and March 2026", TIME),
        ("How many issues on 5 March 2026?", TIME),
        ("How many issues in 2025 and 2026?", TIME),
        ("Issues this year and last year", TIME),
        ("How many issues are on the first floor?", FLOOR),
        ("How many buildings have open issues?", HAVING),
        ("How many departments have overdue issues?", HAVING),
        ("Which rooms have more than 10 issues?", THRESHOLD),
        ("How many issues were resolved late?", LATE_BUT_DONE),
    ],
)
def test_what_cannot_be_looked_up_is_refused(question: str, reason: str) -> None:
    assert refusal(question) == reason


@pytest.mark.parametrize(
    "question",
    [
        "How many issues are not fixed yet?",
        "How many issues haven't been resolved?",
        "How many issues since March 2026?",
        "How many issues in the last three months?",
        "How many overdue issues are waiting to be fixed?",
        "Issues in room no 4",
        "How many rooms does physics have?",
        "Kitne masle theek nahin hue?",
        "How long does it take to fix issues reported in May 2026?",
    ],
)
def test_what_can_be_looked_up_is_not_refused(question: str) -> None:
    assert refusal(question) is None


def test_negations_the_rules_know() -> None:
    for said in ("How many issues haven't been fixed?", "Kitne masle theek nahin hue?"):
        assert choices(plain(in_english(said))).measure == ("open",)


def test_a_name_in_a_follow_up_is_not_a_new_measure() -> None:
    for said in ("and in labs?", "and for physics?", "and plumbing?"):
        assert not mentions_measure(said, read(said))
    for said in ("and the repair cost?", "and how many rooms?", "and rejected ones?"):
        assert mentions_measure(said, read(said))
