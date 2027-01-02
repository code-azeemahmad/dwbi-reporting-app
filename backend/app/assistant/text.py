"""Splitting typed or spoken text into comparable words."""

import re
import unicodedata

_WORD = re.compile(r"[^\W\d_]+|\d+")
_NUMBER_WORDS = {
    word: str(i)
    for i, word in enumerate(
        "one two three four five six seven eight nine ten eleven twelve".split(), start=1
    )
}
# "N four" and "lab two" name a place; "which one" does not.
_BEFORE_A_NUMBER = {"lab", "room", "hall", "floor", "block", "number", "no", "theatre"}


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _joined(text: str) -> str:
    return unicodedata.normalize("NFKC", text)


def words(text: str) -> list[str]:
    """Lower-case words and numbers; "N4", "n-4" and "N four" all give ["n", "4"]."""
    found: list[str] = []
    for raw in _WORD.findall(_joined(text).casefold()):
        if raw.isdecimal():
            found.append(str(int(raw)))
            continue
        word = _singular(raw)
        before = found[-1] if found else ""
        if raw in _NUMBER_WORDS and (len(before) == 1 or before in _BEFORE_A_NUMBER):
            word = _NUMBER_WORDS[raw]
        found.append(word)
    return found


def capitals(text: str) -> set[str]:
    """Words written in capitals, which may be codes such as CSE."""
    return set(re.findall(r"\b[A-Z]{2,6}\b", text))


def plain(text: str) -> str:
    """Spellings that every rule would otherwise have to know: "isn't", "last three months"."""
    text = re.sub(r"(?<=[a-z])n['’]?t\b", " not", text) if "'" in text or "’" in text else text
    return re.sub(
        rf"\b({'|'.join(_NUMBER_WORDS)})(?=\s+(day|week|month|year)s?\b)",
        lambda m: _NUMBER_WORDS[m[1].lower()],
        text,
        flags=re.I,
    )


def is_english(text: str) -> bool:
    """Whether the word checks, which know English only, can be applied."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) > 0.8
