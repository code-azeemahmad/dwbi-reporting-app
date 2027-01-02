"""Room numbers as Urdu speech recognition writes them: "این فور" is N4."""

import re

_LETTERS = dict(
    zip(
        (
            "اے بی سی ڈی ای ایف جی ایچ آئی جے کے ایل ایم"
            " این او پی کیو آر ایس ٹی یو وی ڈبلیو ایکس وائی زیڈ"
        ).split(),
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        strict=True,
    )
)
_NUMBERS = {
    word: str(number)
    for number, both in enumerate(
        (
            "ون ایک",
            "ٹو دو",
            "تھری تین",
            "فور چار",
            "فائیو پانچ",
            "سکس چھ",
            "سیون سات",
            "ایٹ آٹھ",
            "نائن نو",
            "ٹین دس",
            "الیون گیارہ",
            "ٹویلو بارہ",
        ),
        start=1,
    )
    for word in both.split()
}
_PLACES = {"لیب": "lab", "روم": "room", "کمرہ": "room", "کمرے": "room", "ہال": "hall"}


def _choice(names: dict[str, str]) -> str:
    return "|".join(sorted(names, key=len, reverse=True))


_NUMBER = rf"(?P<number>\d+|{_choice(_NUMBERS)})(?!\w)"
_CODE = re.compile(rf"(?<!\w)(?P<letters>(?:(?:{_choice(_LETTERS)})\s+){{1,3}}){_NUMBER}")
_PLACE = re.compile(rf"(?<!\w)(?P<place>{_choice(_PLACES)})\s+(?:نمبر\s+)?{_NUMBER}")


def _number(match: re.Match[str]) -> str:
    said = match["number"]
    return _NUMBERS.get(said) or str(int(said))


def in_latin(text: str) -> str:
    """Codes and numbered places in Latin letters; everything else as it was."""
    text = _CODE.sub(
        lambda m: "".join(_LETTERS[w] for w in m["letters"].split()) + _number(m), text
    )
    return _PLACE.sub(lambda m: f"{_PLACES[m['place']]} {_number(m)}", text)
