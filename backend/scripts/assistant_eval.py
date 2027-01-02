"""How well a model reads questions: 30 with a known reading, without any database.

    docker run --rm --network host -v "$PWD/backend:/app" -e OLLAMA_MODEL=qwen3:0.6b \
        facility-issues-backend python scripts/assistant_eval.py

Uses AI_PROVIDER, OLLAMA_* and GEMINI_* like the API (default: Ollama on this computer).
Options: --only 1-10 runs a part.
"""

import argparse
import asyncio
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://unused@localhost/unused")
os.environ.setdefault("JWT_SECRET", "not-used-by-this-script-" + "0" * 16)
os.environ.setdefault("AI_PROVIDER", "ollama")

from app.assistant import question_graph as graph  # noqa: E402
from app.assistant.llm import FormFiller, build_form_filler, warm_up  # noqa: E402
from app.assistant.look_up import LookUp  # noqa: E402
from app.assistant.names import Name, NameIndex  # noqa: E402
from app.assistant.question_form import INSTRUCTIONS  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.schemas.assistant import AnswerPart  # noqa: E402
from app.seed.initial_data import CATEGORIES, DEPARTMENTS  # noqa: E402
from app.services.assistant_names import _ROOM_TYPE_WORDS, PRIORITY_NAMES, examples  # noqa: E402

TODAY = date(2027, 1, 2)
ROOM_TYPES = ("Classroom", "Lab", "Lecture Theatre")


@dataclass(frozen=True)
class Case:
    question: str
    measure: str = "?"  # "?" accepts any
    split: str | None = None
    task: str = "figure"
    limits: dict[str, str] = field(default_factory=dict)


def case(question: str, measure: str = "?", split: str | None = None, **rest: str) -> Case:
    """`task` is "figure" unless given; the other names are the limits expected."""
    task = rest.pop("task", "figure")
    return Case(question, measure, split, task, rest)


CASES = [
    case("What is the total number of classrooms?", "rooms", room_type="Classroom"),
    case(
        "How many labs are there in the civil department?",
        "rooms",
        room_type="Lab",
        department="CIV",
    ),
    case("How many issues were reported this year?", "issues", period="2027"),
    case("Which building has the most problems?", "issues", "building"),
    case("How much did repairs cost each month in 2026?", "repair_cost", "month", period="2026"),
    case(
        "Show me critical issues that are still open",
        "open",
        "?",
        task="list_issues",
        priority="critical",
    ),
    case("Average time to fix by problem type", "avg_resolution_days", "category"),
    case("How many issues were reported in each department?", "issues", "department"),
    case("Which vendor is the most expensive?", "repair_cost", "vendor"),
    case("What is the capital of France?", task="unsupported"),
    case("How many issues are open right now?", "open"),
    case("Which departments have the most delayed issues?", "delayed", "department"),
    case("Labour cost by department", "labour_cost", "department"),
    case(
        "How many plumbing problems were there last month?",
        "issues",
        category="Plumbing",
        period="December 2026",
    ),
    case("What percentage of issues are resolved on time?", "on_time_pct"),
    case("How many issues did we fix in March 2026?", "resolved_in_period", period="March 2026"),
    case("Which room has the most furniture problems?", "issues", "room", category="Furniture"),
    case(
        "How long does it take to resolve lighting issues?",
        "avg_resolution_days",
        category="Lighting",
    ),
    case(
        "List the overdue issues in CS Labs", "delayed", "?", task="list_issues", building="CS Labs"
    ),
    case("How many buildings do we have?", "rooms", "building", task="members"),
    case("Issues by season", "issues", "season"),
    case("Compare rooms by type", "rooms", "room_type"),
    case("What share of issues gets reopened?", "reopened_pct"),
    case("Average repair cost per job in physics", "avg_repair_cost", department="PHY"),
    case("Backlog per week", "open_at_date", "week"),
    case("Which department has the most issues per room?", "issues_per_room", "department"),
    case("Who won the cricket match yesterday?", task="unsupported"),
    case("Kitne issues abhi open hain?", "open"),
    case("کل کتنے کلاس روم ہیں؟", "rooms", room_type="Classroom"),
    case("پچھلے سال مرمت پر کتنا خرچ ہوا؟", "repair_cost", period="2026"),
    # From here on: written after the word rules, to see how they do on questions they never saw.
    case(
        "Tell me how many lecture theatres the university has", "rooms", room_type="Lecture Theatre"
    ),
    case("Where do most electrical faults occur?", "issues", "?", category="Wiring / Electrical"),
    case(
        "Total spending on repairs in physics last year",
        "repair_cost",
        department="PHY",
        period="2026",
    ),
    case("Is the number of complaints going up?", "issues", "month"),
    case("What is the busiest month for complaints?", "issues", "month"),
    case("How many things are still waiting to be fixed in CS Labs?", "open", building="CS Labs"),
    case("Which contractor did the most jobs?", "repair_jobs", "vendor"),
    case("Give me a list of urgent problems", "?", "?", task="list_issues", priority="critical"),
    case(
        "How many broken chairs were reported this month?",
        "issues",
        category="Furniture",
        period="January 2027",
    ),
    case(
        "Average number of days to close an issue by department",
        "avg_resolution_days",
        "department",
    ),
    case("How many reports were rejected?", "issues", task="list_issues"),
    case("What did we pay for materials in 2025?", "material_cost", period="2025"),
    case("Which building is the most expensive to maintain?", "repair_cost", "building"),
    case("Compare civil and physics", task="unclear"),
    case("Who is the best teacher?", task="unsupported"),
    case("Tell me a joke", task="unsupported"),
    case("Number of issues per building for each priority", "issues", "building"),
    case("Kis building mein sab se zyada masle hain?", "issues", "building"),
    case("کس عمارت میں سب سے زیادہ مسائل ہیں؟", "issues", "building"),
    case("ہر مہینے کتنے مسائل رپورٹ ہوئے؟", "issues", "month"),
    # And these after the rules were corrected with the twenty above.
    case("How many water leaks did we have in 2026?", "issues", category="Plumbing", period="2026"),
    case("Show the trend of cleaning complaints", "issues", "month", category="Cleanliness"),
    case("Which floor tiles are best?", task="unclear"),
    case("How old is the university?", task="unsupported"),
    case(
        "Maintenance expenses per department this year", "repair_cost", "department", period="2027"
    ),
    case("How many rooms does chemical have?", "rooms", department="CHE"),
    case("Which rooms get reported again and again?", "issues", "room"),
    case("How quickly are critical problems fixed?", "avg_resolution_days", priority="critical"),
    case(
        "List all lighting complaints from last week",
        "?",
        "?",
        task="list_issues",
        category="Lighting",
        period="last week",
    ),
    case("Number of unresolved problems by priority", "open", "priority"),
    case("Kaunsi department mein sab se zyada kharcha hua?", "repair_cost", "department"),
    case("پچھلے مہینے کتنے مسائل حل ہوئے؟", "resolved_in_period", period="December 2026"),
]


def known_names() -> list[Name]:
    names: list[Name] = [*PRIORITY_NAMES]
    names += [Name("category", c[0], c[0], also=examples(c[1])) for c in CATEGORIES]
    names += [Name("room_type", k, k, also=_ROOM_TYPE_WORDS.get(k.lower(), ())) for k in ROOM_TYPES]
    for d in DEPARTMENTS:
        names.append(Name("department", d.code, d.name, code=d.code))
        for b in d.buildings:
            names.append(Name("building", b.name, b.name, department=d.code))
    return names


def problems(wanted: Case, found: list[LookUp], status: str) -> list[str]:
    task, measure, split, limits = wanted.task, wanted.measure, wanted.split, wanted.limits
    if task in ("unsupported", "unclear"):
        return [] if status == task else [f"status {status}"]
    if not found:
        return [f"status {status}"]
    got, wrong = found[0], []
    if got.task != task:
        wrong.append(f"task {got.task}")
    if measure not in ("?", got.measure):
        wrong.append(f"measure {got.measure}")
    if split != "?" and got.split_by != split:
        wrong.append(f"split {got.split_by}")
    have = {n.kind: n.id for n in got.limits} | ({"period": got.period.label} if got.period else {})
    if have != limits:
        wrong.append(f"limits {have}")
    return wrong


class Counted:
    """Passes questions on to the model and remembers how many there were."""

    def __init__(self, filler: FormFiller) -> None:
        self.filler, self.calls = filler, 0

    async def fill(self, form: type, messages: list) -> object:
        self.calls += 1
        return await self.filler.fill(form, messages)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default=f"1-{len(CASES)}")
    args = parser.parse_args()
    first, last = map(int, args.only.split("-"))

    settings = get_settings()
    filler = build_form_filler(settings)
    if filler is None:
        sys.exit("AI_PROVIDER is none")
    names = known_names()
    found: list[LookUp] = []

    async def look_up(one: LookUp) -> AnswerPart:
        found.append(one)
        return AnswerPart(sentence="", understood=[])

    model = Counted(filler)
    tools = graph.Tools(model, NameIndex(names), True, None, TODAY, look_up)
    started = time.perf_counter()
    await warm_up(settings, INSTRUCTIONS)
    print(f"loading {time.perf_counter() - started:.1f}s", flush=True)
    right, times = 0, []
    for number, wanted in enumerate(CASES[first - 1 : last], start=first):
        found.clear()
        model.calls = 0
        started = time.perf_counter()
        try:
            answered = await graph.answer(tools, wanted.question, None)
            wrong = problems(wanted, found, answered.response.status)
        except Exception as error:  # noqa: BLE001 - a failed question counts as wrong
            wrong = [type(error).__name__]
        times.append(time.perf_counter() - started)
        right += not wrong
        mark = "ok " if not wrong else "BAD"
        took = f"{times[-1]:5.1f}s {model.calls} calls"
        print(f"{number:2} {mark} {took}  {wanted.question} {'; '.join(wrong)}", flush=True)
    times.sort()
    middle = times[len(times) // 2]
    print(f"{right}/{len(times)} right, median {middle:.1f}s, slowest {times[-1]:.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
