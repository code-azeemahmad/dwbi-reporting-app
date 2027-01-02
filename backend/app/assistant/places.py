"""Where a spoken report says the problem is. Contradictions are shown, never guessed."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.assistant.names import Match, Name, of_kind
from app.assistant.text import words

MAX_OPTIONS = 6
_NUMBERED_ROOM = re.compile(
    r"\b(?:room|class ?room|lab|hall)\s+(?:number\s+|no\.?\s+)?([a-z]{0,3}[- ]?\d{1,4})\b", re.I
)
_ROOM_WORDS = frozenset("room classroom lab hall theatre".split())
# "In 101" is about a room; "in 12 days" and "in 3 rooms" are not.
_BEFORE_A_ROOM_NUMBER = frozenset("in at is".split())
_COUNTED = _ROOM_WORDS | frozenset(
    "minute hour day week month year o clock am pm time place building person people"
    " student".split()
)
_ORDINALS = ("ground", "first", "second", "third", "fourth", "fifth", "sixth")
_SHORT = ("", "1st", "2nd", "3rd", "4th", "5th", "6th")
_SAID_FLOOR = re.compile(rf"\b({'|'.join([*_ORDINALS, *_SHORT[1:]])})\s+floor\b", re.I)


@dataclass(frozen=True)
class Place:
    """A building, perhaps with a floor and a room in it."""

    department_id: str
    building_id: str
    building: str
    floor_id: str | None = None
    floor: str | None = None
    room_id: str | None = None
    room: str | None = None
    room_name: str | None = None

    @property
    def label(self) -> str:
        return " · ".join(p for p in (self.building, self.floor, self.room) if p)

    @property
    def most_exact_id(self) -> str:
        return self.room_id or self.floor_id or self.building_id


@dataclass(frozen=True)
class Location:
    found: Place | None = None
    # When it is not clear: what the reporter can choose from, and why.
    options: list[Place] = field(default_factory=list)
    note: str | None = None


def _floor_names(name: str) -> tuple[str, ...]:
    """ "First Floor" is also "1st floor", and a floor called "Ground" is "ground floor"."""
    first = name.split()[0].lower() if name.split() else ""
    if first not in _ORDINALS:
        return ()
    short = _SHORT[_ORDINALS.index(first)]
    return tuple(f"{n} floor" for n in (first, short) if n)


def names_of(places: Iterable[Place]) -> list[Name]:
    """Each place by its own name. Floors and rooms carry the building they are in."""
    names = []
    for p in places:
        also: tuple[str, ...] = ()
        if p.room:
            kind, label, also = "room", p.room, (p.room_name,) if p.room_name else ()
        elif p.floor:
            kind, label, also = "floor", p.floor, _floor_names(p.floor)
        else:
            kind, label = "building", p.building
        names.append(
            Name(
                kind,  # type: ignore[arg-type]
                p.most_exact_id,
                label,
                parent=p.building_id,
                department=p.department_id,
                also=also,
            )
        )
    return names


def _means_a_room(match: Match, said: list[str]) -> bool:
    """ "3 fans in N4" is not about room 3, but "in 101" is about room 101."""
    at = match.start
    if match.end - at > 1 or not said[at].isdecimal():
        return True
    before, after = said[max(at - 2, 0) : at], said[at + 1 : at + 2]
    if before and before[-1] in ("number", "no"):
        before = before[:-1]
        return bool(before) and before[-1] in _ROOM_WORDS
    if before and before[-1] in _ROOM_WORDS:
        return True
    return bool(before) and before[-1] in _BEFORE_A_ROOM_NUMBER and not _COUNTED & set(after)


def _unknown(said: list[str], text: str, matches: list[Match]) -> str | None:
    """A floor, or a room with the same letters as a known one, that does not exist."""
    floor = _SAID_FLOOR.search(text)
    if floor and not of_kind(matches, "floor"):
        return f"the {floor[0].lower()}"
    taken = {i for m in matches for i in range(m.start, m.end)}
    for match in matches:
        prefix = said[match.start : match.end - 1]
        if match.name.kind != "room" or not prefix or not said[match.end - 1].isdecimal():
            continue
        for at in range(len(said) - len(prefix)):
            number = at + len(prefix)
            if said[at:number] == prefix and said[number].isdecimal() and number not in taken:
                name = " ".join(prefix)
                return f"{name} {said[number]}" if len(name) > 2 else name.upper() + said[number]
    return None


def _listed(labels: Iterable[str]) -> str:
    found = list(dict.fromkeys(labels))
    return found[0] if len(found) == 1 else f"{', '.join(found[:-1])} and {found[-1]}"


def _from_rooms(rooms: list[Place], buildings: list[Place], floors: list[Place]) -> Location:
    said = {b.building_id for b in buildings}
    inside = [r for r in rooms if r.building_id in said] if said else rooms
    if not inside:
        note = (
            f"{_listed(str(r.room) for r in rooms)} is in {_listed(r.building for r in rooms)},"
            f" not in {_listed(b.building for b in buildings)}. Which one is right?"
        )
        return Location(options=[*rooms, *buildings][:MAX_OPTIONS], note=note)
    here = {r.building_id for r in inside}
    # "The ground floor" is one in every building: those of these rooms count.
    floors = [f for f in floors if f.building_id in here] or floors
    on_floor = [r for r in inside if r.floor_id in {f.floor_id for f in floors} or not floors]
    if not on_floor:
        note = (
            f"{_listed(str(r.room) for r in inside)} is on the"
            f" {_listed(str(r.floor) for r in inside)},"
            f" not on the {_listed(str(f.floor) for f in floors)}. Is this the right room?"
        )
        return Location(options=inside[:MAX_OPTIONS], note=note)
    if len(on_floor) == 1:
        return Location(on_floor[0])
    return Location(options=on_floor[:MAX_OPTIONS], note="Which of these places do you mean?")


def locate(text: str, matches: list[Match], places: dict[str, Place]) -> Location:
    said = words(text)
    rooms = [places[n.id] for n in of_kind([m for m in matches if _means_a_room(m, said)], "room")]
    buildings = [places[n.id] for n in of_kind(matches, "building")]
    floor_places = [places[n.id] for n in of_kind(matches, "floor")]
    missing = _unknown(said, text, matches)
    if rooms:
        location = _from_rooms(rooms, buildings, floor_places)
        if missing is None or location.found is None:
            return location
        note = f"I could not find {missing}. Is this the right place?"
        return Location(options=[location.found], note=note)
    unknown = _NUMBERED_ROOM.search(text)
    note = (
        f"I could not find room {unknown[1].upper()}. Please choose it below." if unknown else None
    )
    if missing and not note:
        note = f"I could not find {missing}. Please choose the place below."
    if len(buildings) > 1:
        return Location(options=buildings[:MAX_OPTIONS], note="Which building is it?")
    if not buildings:
        return Location(note=note or "I did not hear a place. Please choose it below.")
    inside = [f for f in floor_places if f.building_id == buildings[0].building_id]
    return Location(inside[0] if len(inside) == 1 else buildings[0], note=note)
