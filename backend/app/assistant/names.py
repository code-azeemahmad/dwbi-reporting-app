"""Recognising real places, departments and problem types in a sentence. No model involved."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from app.assistant.text import capitals, words

Kind = Literal["department", "building", "floor", "room", "category", "room_type", "priority"]
Phrase = tuple[str, ...]

# Dropped one after the other from the end: "Civil Engineering Department" is also "civil".
_GENERIC_ENDINGS = ("department", "engineering")
MIN_SHORT_NAME = 4
_CATCH_ALL = {"other", "general", "miscellaneous", "unknown"}


@dataclass(frozen=True)
class Name:
    kind: Kind
    id: str
    label: str
    # The building of a room or floor, the department of a building.
    parent: str | None = None
    department: str | None = None
    code: str | None = None
    # Other ways to say it.
    also: tuple[str, ...] = ()

    @property
    def key(self) -> tuple[Kind, str]:
        return self.kind, self.id


@dataclass(frozen=True)
class Match:
    name: Name
    start: int
    end: int


def _phrases(name: Name) -> set[Phrase]:
    """A label with its alternatives: "Mathematics (Maths)", "Wiring / Electrical"."""
    outside = re.sub(r"\([^)]*\)", " ", name.label)
    inside = re.findall(r"\(([^)]*)\)", name.label)
    texts = [name.label, outside, *inside, *name.also]
    if name.kind == "priority":
        texts = list(name.also)  # "high" alone is not about priority: "high costs"
    if name.kind == "category":
        texts += outside.split("/")
        # "Other buildings" is not about the type of problem called "Other".
        texts = [f"{t} problem" if t.strip().lower() in _CATCH_ALL else t for t in texts]
    return {p for t in texts if (p := tuple(words(t)))}


def _short_names(names: Sequence[Name]) -> dict[Phrase, Name]:
    """Department names without their generic endings, where that stays unmistakable."""
    full = {n.key: _phrases(n) for n in names if n.kind == "department"}
    short: dict[Phrase, Name] = {}
    for name in names:
        for phrase in full.get(name.key, ()):
            for ending in _GENERIC_ENDINGS:
                if len(phrase) < 2 or phrase[-1] != ending:
                    continue
                phrase = phrase[:-1]
                clash = any(
                    other[: len(phrase)] == phrase
                    for key, phrases in full.items()
                    if key != name.key
                    for other in phrases
                )
                if not clash and len("".join(phrase)) >= MIN_SHORT_NAME:
                    short[phrase] = name
    return short


class NameIndex:
    """Looks for names in text; the longest match wins, so "Lab 1" is not read as "Lab"."""

    def __init__(self, names: Iterable[Name]) -> None:
        self.names = tuple(names)
        self._by_phrase: dict[Phrase, list[Name]] = {}
        for name in self.names:
            for phrase in _phrases(name):
                self._by_phrase.setdefault(phrase, []).append(name)
        for phrase, name in _short_names(self.names).items():
            self._by_phrase.setdefault(phrase, [name])
        self._longest = max(map(len, self._by_phrase), default=0)
        self._by_code = {n.code: n for n in self.names if n.code}

    def find(self, text: str) -> list[Match]:
        said = words(text)
        taken = [False] * len(said)
        found: list[Match] = []
        for size in range(min(self._longest, len(said)), 0, -1):
            for start in range(len(said) - size + 1):
                end = start + size
                names = self._by_phrase.get(tuple(said[start:end]))
                if names is None or any(taken[start:end]):
                    continue
                taken[start:end] = [True] * size
                found += [Match(n, start, end) for n in names]
        for code in capitals(text) & self._by_code.keys():
            name = self._by_code[code]
            if all(m.name.key != name.key for m in found) and code.casefold() in said:
                at = said.index(code.casefold())
                found = [m for m in found if not m.start <= at < m.end]
                found.append(Match(name, at, at + 1))
        return sorted(found, key=lambda m: (m.start, m.name.label))


def of_kind(matches: Iterable[Match], kind: Kind) -> list[Name]:
    return list({m.name.key: m.name for m in matches if m.name.kind == kind}.values())


def narrowed(rooms: list[Name], buildings: list[Name], departments: list[Name]) -> list[Name]:
    """Of rooms with the same number, those in the building or department also mentioned."""
    for chosen, attribute in ((buildings, "parent"), (departments, "department")):
        ids = {c.id for c in chosen}
        inside = [r for r in rooms if getattr(r, attribute) in ids]
        rooms = inside or rooms
    return rooms
