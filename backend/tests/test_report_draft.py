"""Spoken reports turned into a filled-in form (ADR-026)."""

import asyncio
from dataclasses import replace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant import llm
from app.assistant.report_form import own_words, priority_for, without_opening
from app.assistant.report_words import gloss
from app.assistant.spoken_codes import in_latin
from app.models import Building, Floor, Issue, IssueCategory, Room
from app.models.enums import RoleName
from tests.assistant.fakes import ScriptedFiller
from tests.conftest import LoginAs
from tests.factories import Location, make_location, make_user

API = "/api/v1/assistant"
NOISY = {
    "title": "Ceiling fan is noisy",
    "description": "The fan makes noise all the time. Please check and repair it.",
    "category": "Lighting",
    "priority": "medium",
}


async def add_building(db: AsyncSession, loc: Location, name: str, *rooms: str) -> Building:
    """With a ground floor for the first rooms and a first floor for the last."""
    building = Building(department_id=loc.department.id, name=name)
    db.add(building)
    await db.flush()
    floors = [
        Floor(building_id=building.id, name=n, floor_number=i)
        for i, n in enumerate(("Ground Floor", "First Floor"))
    ]
    db.add_all(floors)
    await db.flush()
    db.add_all(Room(floor_id=floors[r == rooms[-1]].id, room_number=r) for r in rooms)
    await db.commit()
    return building


@pytest.fixture
async def campus(db: AsyncSession) -> Location:
    loc = await make_location(db, "CSX")
    await add_building(db, loc, "CS Lecture Theatres", "N3", "N4")
    await add_building(db, loc, "CS Labs", "Lab 1", "Lab 2")
    db.add(Building(department_id=loc.department.id, name="Main Building"))
    for name, about, title in (
        ("Lighting", "Lights, tubes and fixtures", "Lights not working"),
        ("Plumbing", "Taps, pipes, washrooms and leaks", "Plumbing problem"),
        ("Other", "Anything not covered above", None),
    ):
        db.add(IssueCategory(name=name, description=about, template_title=title))
    await db.commit()
    return loc


@pytest.fixture
async def teacher(db: AsyncSession, login_as: LoginAs, campus: Location) -> AsyncClient:
    return await login_as(await make_user(db, (RoleName.TEACHER, campus.department.id)))


def script(app: FastAPI, *answers: dict[str, Any] | None) -> ScriptedFiller:
    app.state.form_filler = ScriptedFiller(*answers)
    return app.state.form_filler


async def draft(client: AsyncClient, text: str) -> dict:
    response = await client.post(f"{API}/report-draft", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def labels(answer: dict) -> list[str]:
    return [p["label"] for p in answer["place_options"]]


# With a model ------------------------------------------------------------------------


async def test_a_spoken_report_fills_the_form(
    app: FastAPI, db: AsyncSession, teacher: AsyncClient
) -> None:
    script(app, NOISY)
    said = "Report this issue: location is N four, the fan is making noise and it does not stop"
    answer = await draft(teacher, said)
    assert answer["place"]["label"] == "CS Lecture Theatres · First Floor · N4"
    assert answer["place"]["room_id"] and answer["place_options"] == []
    assert answer["title"] == "Ceiling fan is noisy" and answer["priority"] == "medium"
    assert answer["category_id"] and answer["written_by_model"]
    # The reporter's own words stay readable for the chairman.
    assert answer["description"].startswith("The fan makes noise all the time.")
    assert (
        "“Location is N four, the fan is making noise and it does not stop”"
        in (answer["description"])
    )
    assert await db.scalar(select(func.count()).select_from(Issue)) == 0  # only a suggestion


@pytest.mark.parametrize(
    ("change", "hint"),
    [
        ({"description": "All 12 fans make noise. Please check and repair."}, "Nobody said 12"),
        ({"description": "The fan makes noise in Lab 2. Please repair it."}, "Nobody said 2"),
        ({"description": "The fan makes noise in the CS Labs. Please repair."}, "place"),
        ({"description": "Short"}, "characters"),
        ({"description": "No one came. All fans make noise in N4. 2 stopped."}, "Nobody said 2."),
        ({"title": "Elevator cable", "description": "Passengers trapped upstairs."}, "closer"),
    ],
)
async def test_what_nobody_said_is_sent_back(
    app: FastAPI, teacher: AsyncClient, change: dict, hint: str
) -> None:
    filler = script(app, NOISY | change, NOISY)
    answer = await draft(teacher, "The fan in N4 is making noise")
    assert hint in filler.last_question and answer["title"] == NOISY["title"]


async def test_own_words_after_two_bad_answers(app: FastAPI, teacher: AsyncClient) -> None:
    filler = script(app, None, NOISY | {"title": "15 fans burned"})
    answer = await draft(teacher, "Please report this problem: a tap in N4 is leaking")
    assert len(filler.asked) == 2 and not answer["written_by_model"]
    assert answer["description"] == "A tap in N4 is leaking"
    assert answer["title"] == "Plumbing problem"  # the ready-made title of the type


async def test_the_type_survives_a_rejected_text(app: FastAPI, teacher: AsyncClient) -> None:
    script(app, NOISY | {"title": "15 fans burned"})
    answer = await draft(teacher, "The fan in N4 is making noise")
    assert not answer["written_by_model"] and answer["category_id"]
    assert answer["title"] == "The fan in N4 is making noise"  # not the type's ready-made title


async def test_urdu_reaches_the_model_with_its_meaning(app: FastAPI, teacher: AsyncClient) -> None:
    filler = script(
        app, NOISY, NOISY | {"title": "Tap leaks", "description": "The tap is leaking."}
    )
    answer = await draft(teacher, "لیب دو میں نل سے پانی لیک ہو رہا ہے")
    assert "Word by word: lab 2 in tap" in filler.asked[0][-1][1]
    assert "That is the example" in filler.last_question  # a small model likes to copy it
    assert answer["title"] == "Tap leaks" and answer["place"]["label"].endswith("Lab 2")
    assert "نل سے پانی" in answer["description"]


async def test_other_fields_repeated_in_the_text_are_removed(
    app: FastAPI, teacher: AsyncClient
) -> None:
    script(app, NOISY | {"description": "The fan makes noise. Please repair it. Priority: medium"})
    answer = await draft(teacher, "The fan in N4 is making noise")
    assert answer["description"].startswith("The fan makes noise. Please repair it.\n")


async def test_a_slow_model_is_not_waited_for(
    app: FastAPI, teacher: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Slow:
        async def fill(self, *_: object) -> None:
            await asyncio.sleep(30)

    app.state.form_filler = Slow()
    monkeypatch.setattr(app.state.settings, "ai_timeout_seconds", 0.2)
    answer = await draft(teacher, "A tap in N4 is leaking")
    assert answer["place"]["room_id"] and not answer["written_by_model"]


# Places ------------------------------------------------------------------------------


async def test_a_contradiction_is_shown_and_not_decided(app: FastAPI, teacher: AsyncClient) -> None:
    """The example from the request: N4 is not in CS Labs."""
    app.state.form_filler = None
    answer = await draft(teacher, "Report this issue: location is N4, building is CS Labs")
    assert answer["place"] is None
    assert labels(answer) == ["CS Lecture Theatres · First Floor · N4", "CS Labs"]
    assert answer["place_note"] == (
        "N4 is in CS Lecture Theatres, not in CS Labs. Which one is right?"
    )


@pytest.mark.parametrize("said", ["Report this issue: location is N4", "یہ کمرہ این فور ہے"])
async def test_only_a_place_is_not_a_problem(app: FastAPI, teacher: AsyncClient, said: str) -> None:
    """A model would invent one."""
    filler = script(app, NOISY)
    answer = await draft(teacher, said)
    assert answer["place"]["room_id"] and filler.asked == []
    assert answer["title"] is None and answer["category_id"] is None


@pytest.mark.parametrize(
    ("said", "label", "note"),
    [
        ("3 lights are broken in N4", "CS Lecture Theatres · First Floor · N4", None),
        ("The light in lab two is off", "CS Labs · First Floor · Lab 2", None),
        ("Leak on the first floor of CS Labs", "CS Labs · First Floor", None),
        ("این فور میں پنکھا خراب ہے", "CS Lecture Theatres · First Floor · N4", None),
        ("The tap in lab 9 of CS Labs leaks", "CS Labs", "room 9"),
        ("The light in room 101 is off", "Building A · Ground · 101", None),
        ("The light is off", None, "did not hear a place"),
        ("N4 on the ground floor is dark", None, "not on the Ground Floor"),
        ("It leaks between N3 and N4", None, "Which of these"),
        ("The fan in N4 on the second floor is broken", None, "find the second floor"),
        ("The lights in N5 next to N4 are off", None, "find N5"),
        ("The tap on the 2nd floor of CS Labs leaks", "CS Labs", "find the 2nd floor"),
        ("The tap on the 1st floor of CS Labs leaks", "CS Labs · First Floor", None),
        ("In 101 days no one came to fix the fan", None, "did not hear a place"),
        ("Fan number 101 is broken", None, "did not hear a place"),
        ("Room number 101 is dark", "Building A · Ground · 101", None),
        ("Main Building ka darwaza toota hai", "Main Building", None),
        ("N 4 ka AC kaam nahi kar raha", "CS Lecture Theatres · First Floor · N4", None),
        ("fan broken \u1369 in N4", "CS Lecture Theatres · First Floor · N4", None),
    ],
)
async def test_places(
    app: FastAPI, teacher: AsyncClient, said: str, label: str | None, note: str | None
) -> None:
    app.state.form_filler = None
    answer = await draft(teacher, said)
    assert (answer["place"] or {}).get("label") == label
    assert (note in answer["place_note"]) if note else answer["place_note"] is None


async def test_closed_and_foreign_places_are_not_offered(
    app: FastAPI, db: AsyncSession, teacher: AsyncClient
) -> None:
    app.state.form_filler = None
    other = await make_location(db, "OTH")
    await add_building(db, other, "Secret Annex", "X1", "X7")
    await db.execute(
        Room.__table__.update().values(is_active=False).where(Room.room_number == "N3")
    )
    await db.commit()
    for said in ("The light in X7 is off", "Secret Annex has no light", "The light in N3 is off"):
        answer = await draft(teacher, said)
        assert answer["place"] is None and answer["place_options"] == []
        assert "Annex" not in str(answer["place_note"])


# Small rules -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "chosen", "expected"),
    [
        ("The socket gives electric shocks", "critical", "critical"),
        ("There are sparks and smoke", "low", "high"),
        ("The wall needs paint", "critical", "high"),
        ("No danger, the wall needs paint", "low", "low"),
        ("ساکٹ سے کرنٹ لگتا ہے", "medium", "high"),
        ("Lab 1 mein aag lagi hai", "critical", "critical"),
        ("N4 mein current lag raha hai", "medium", "high"),
        ("socket se chingari nikal rahi", "low", "high"),
        ("koi khatra nahi, deewar gandi hai", "low", "low"),
    ],
)
def test_only_danger_makes_a_report_critical(said: str, chosen: str, expected: str) -> None:
    assert priority_for(said, chosen) == expected


def test_spoken_codes_and_openings() -> None:
    assert in_latin("این فور میں") == "N4 میں"
    assert in_latin("لیب نمبر دو") == "lab 2"
    assert in_latin("پنکھا خراب ہے") == "پنکھا خراب ہے"
    assert gloss("لیب ٹو میں اے سی کام نہیں کر رہا") == "lab 2 in AC not working کر رہا"
    assert gloss("The main fan is off") == "The main fan is off"
    assert without_opening("Report this issue: the fan is off") == "The fan is off"
    assert without_opening("Report an issue") == "Report an issue"
    assert without_opening("Report this issue office fan is off") == "Office fan is off"
    assert len(own_words("x" * 1400, None).title) <= 120


# Who may use it ----------------------------------------------------------------------


@pytest.mark.parametrize("role", [RoleName.SYSTEM_ADMIN, RoleName.MAINTENANCE_OFFICER])
async def test_only_reporters(
    app: FastAPI, db: AsyncSession, login_as: LoginAs, role: RoleName
) -> None:
    filler = script(app, NOISY)
    client = await login_as(await make_user(db, (role, None)))
    response = await client.post(f"{API}/report-draft", json={"text": "The fan is broken"})
    assert response.status_code == 403 and filler.asked == []
    assert (await client.get(f"{API}/status", params={"use": "reports"})).status_code == 403


async def test_sign_in_length_and_limit(
    app: FastAPI, client: AsyncClient, teacher: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.state.form_filler = None
    url = f"{API}/report-draft"
    assert (await teacher.post(url, json={"text": "  fan "})).status_code == 422
    assert (await teacher.post(url, json={"text": "x" * 1501})).status_code == 422
    for _ in range(app.state.assistant_limiter.max_attempts):
        await draft(teacher, "The fan is broken")
    assert (await teacher.post(url, json={"text": "The fan is broken"})).status_code == 429


async def test_limit_for_everybody_together(
    app: FastAPI, teacher: AsyncClient, db: AsyncSession, login_as: LoginAs, campus: Location
) -> None:
    app.state.form_filler = None
    app.state.assistant_total_limiter = replace(app.state.assistant_total_limiter, max_attempts=1)
    await draft(teacher, "The fan is broken")
    other = await login_as(await make_user(db, (RoleName.TEACHER, campus.department.id)))
    response = await other.post(f"{API}/report-draft", json={"text": "The fan is broken"})
    assert response.status_code == 429


async def test_status_for_reporters_warms_up_their_instructions(
    app: FastAPI, teacher: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    warmed: list[str] = []

    async def ready(_: object) -> bool:
        return True

    async def warm_up(_: object, instructions: str) -> None:
        warmed.append(instructions)

    monkeypatch.setattr(llm, "is_ready", ready)
    monkeypatch.setattr(llm, "warm_up", warm_up)
    response = await teacher.get(f"{API}/status", params={"use": "reports"})
    assert response.json()["available"] and "Lighting: Lights, tubes" in warmed[0]
    # Questions about figures stay closed to teachers.
    assert (await teacher.get(f"{API}/status")).status_code == 403
