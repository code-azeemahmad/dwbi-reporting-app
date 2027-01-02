"""How well a model writes reports from what teachers say: made-up examples, without a database.

    docker run --rm --network host -v "$PWD/backend:/app" -e OLLAMA_MODEL=qwen3:0.6b \
        facility-issues-backend python scripts/report_eval.py

Place, category and priority are compared with what is expected; the text is printed to be read.
A number as the only argument is the example to start with.
"""

import asyncio
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://unused@localhost/unused")
os.environ.setdefault("JWT_SECRET", "not-used-by-this-script-" + "0" * 16)
os.environ.setdefault("AI_PROVIDER", "ollama")

from app.assistant.llm import build_form_filler, warm_up  # noqa: E402
from app.assistant.names import Name, NameIndex  # noqa: E402
from app.assistant.places import Place, names_of  # noqa: E402
from app.assistant.report_form import CategoryInfo, instructions  # noqa: E402
from app.assistant.report_graph import Draft, Tools, draft  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.seed.initial_data import CATEGORIES, CATEGORY_TEMPLATES, DEPARTMENTS  # noqa: E402
from app.services.assistant_names import examples  # noqa: E402


@dataclass(frozen=True)
class Case:
    said: str
    place: str | None  # the end of its label; None when it has to ask
    categories: str  # any of these, separated by |
    priorities: str = "low|medium|high"


CASES = [
    Case(
        "Report this issue: location is N4, the ceiling fan is making a loud noise",
        "N4",
        "Wiring / Electrical|Infrastructure",
    ),
    Case("Report this issue: location is N4, building is CS Labs", None, "nothing"),
    Case(
        "the projector in lab two is not turning on and I have a class tomorrow",
        "Lab 2",
        "Wiring / Electrical|Other",
    ),
    Case(
        "there are sparks coming out of the socket in N7",
        "N7",
        "Wiring / Electrical",
        "high|critical",
    ),
    Case(
        "water is leaking from the washroom tap on the ground floor of CS Labs",
        "Ground Floor",
        "Plumbing",
    ),
    Case("five chairs are broken in N12", "N12", "Furniture"),
    Case("room N3 is very dirty, nobody has cleaned it this week", "N3", "Cleanliness"),
    Case("one tube light is flickering in lab 3", "Lab 3", "Lighting", "low|medium"),
    Case("the door of N1 does not lock", "N1", "Infrastructure"),
    Case(
        "the AC in N10 is not cooling, students are complaining", "N10", "Wiring / Electrical|Other"
    ),
    Case("این فور میں پنکھا خراب ہے", "N4", "Wiring / Electrical|Infrastructure|Other"),
    Case("لیب ون میں پانی لیک ہو رہا ہے", "Lab 1", "Plumbing"),
    Case("N5 mein light kharab hai, please theek karwa dein", "N5", "Lighting"),
    Case("paint is coming off the wall in N2", "N2", "Infrastructure", "low|medium"),
    # Written after the rules were finished.
    Case("the whiteboard in N9 is cracked and we cannot write on it", "N9", "Furniture"),
    Case(
        "hello I want to report that two windows on the first floor of CS Lecture Theatres"
        " do not close",
        "First Floor",
        "Infrastructure",
    ),
    Case("there is a bad smell from the drain near lab one", "Lab 1", "Plumbing|Cleanliness"),
    Case("no electricity in N 6 since morning", "N6", "Wiring / Electrical|Lighting"),
    Case(
        "location lab four, computers are not starting after the power cut",
        "Lab 4",
        "Wiring / Electrical|Other",
    ),
    Case("N8 mein kursiyan tooti hui hain", "N8", "Furniture"),
    Case("کمرہ این گیارہ میں دروازہ بند نہیں ہوتا", "N11", "Infrastructure"),
    Case("lab 3 ki chhat se pani tapak raha hai", "Lab 3", "Plumbing|Infrastructure"),
    Case(
        "bare wires are hanging from the wall in N2, a student could touch them",
        "N2",
        "Wiring / Electrical",
        "high|critical",
    ),
    Case("dustbins are full in N3 and N4", None, "Cleanliness"),
]


def known() -> tuple[tuple[CategoryInfo, ...], dict[str, Place], NameIndex]:
    categories = tuple(
        CategoryInfo(name, name, about, CATEGORY_TEMPLATES.get(name, (None,))[0])
        for name, about, _ in sorted(CATEGORIES)
    )
    places = []
    for building in DEPARTMENTS[0].buildings:
        b = ("CSE", building.name, building.name)
        places.append(Place(*b))
        for floor, rooms in (("Ground Floor", building.ground), ("First Floor", building.first)):
            places.append(Place(*b, f"{building.name}/{floor}", floor))
            places += [Place(*b, f"{building.name}/{floor}", floor, r, r) for r in rooms]
    names = [
        *names_of(places),
        *(Name("category", c.id, c.name, also=examples(c.description)) for c in categories),
    ]
    return categories, {p.most_exact_id: p for p in places}, NameIndex(names)


def problems(wanted: Case, got: Draft) -> list[str]:
    found, wrong = got.location.found, []
    if (wanted.place is None) != (found is None) or (
        found and wanted.place and not found.label.endswith(wanted.place)
    ):
        wrong.append(f"place {found and found.label}")
    if got.written is None:
        return wrong if wanted.categories == "nothing" else [*wrong, "nothing understood"]
    if got.written.category not in wanted.categories.split("|"):
        wrong.append(f"category {got.written.category}")
    if got.written.priority not in wanted.priorities.split("|"):
        wrong.append(f"priority {got.written.priority}")
    if not got.by_model:
        wrong.append("own words")
    return wrong


async def main() -> None:
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    settings = get_settings()
    categories, places, index = known()
    tools = Tools(build_form_filler(settings), index, places, categories)
    started = time.perf_counter()
    await warm_up(settings, instructions(categories))
    print(f"loading {time.perf_counter() - started:.1f}s", flush=True)
    right = 0
    for number, wanted in enumerate(CASES[first - 1 :], start=first):
        started = time.perf_counter()
        got = await draft(tools, wanted.said)
        took = time.perf_counter() - started
        wrong = problems(wanted, got)
        right += not wrong
        print(f"{number:2} {'BAD' if wrong else 'ok '} {took:5.1f}s {wanted.said} {wrong or ''}")
        if w := got.written:
            print(
                f"      {w.category} / {w.priority} / {w.title}\n      {w.description}", flush=True
            )
    print(f"{right}/{len(CASES) - first + 1} right")


if __name__ == "__main__":
    asyncio.run(main())
