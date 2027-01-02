"""Everyday Urdu, in Urdu or Latin letters, turned into the English words the rules know.

Not a translator: a word list for questions about rooms, issues and repairs. A question with
Urdu words outside the list is left as it is, and the language model reads it instead.
"""

import re

_URDU_LETTERS = re.compile(r"[\u0600-\u06ff]")
_TOKEN = re.compile(r"[\u0600-\u06d3\u06d5-\u06ff]+|[^\W_]+|[^\w\s]")

# Longer phrases first: they are replaced before single words.
_PHRASES = {
    "سب سے زیادہ": "most",
    "سب سے کم": "least",
    "کتنا وقت": "how long",
    "کتنی دیر": "how long",
    "کتنا خرچ": "how much cost",
    "لیکچر تھیٹر": "lecture theatre",
    "کلاس روم": "classroom",
    "کلاس رومز": "classrooms",
    "حل نہیں": "not resolved",
    "ٹھیک نہیں": "not fixed",
    "hal nahin": "not resolved",
    "theek nahin": "not fixed",
    "sab se zyada": "most",
    "sab se ziada": "most",
    "sabse zyada": "most",
    "sab se kam": "least",
    "kitna waqt": "how long",
    "kitni der": "how long",
    "hal nahi": "not resolved",
    "theek nahi": "not fixed",
    "pichle saal": "last year",
    "pichlay saal": "last year",
    "is saal": "this year",
    "pichle mahine": "last month",
    "is mahine": "this month",
    "pichle hafte": "last week",
    "is hafte": "this week",
}
_WORDS = {
    "how many": "کتنے کتنی kitne kitni kitnay",
    "how much": "کتنا kitna",
    "total": "کل ٹوٹل kul",
    "which": "کس کون کونسی کونسے کونسا kis kon kaun konsi konse konsa kaunsi kaunsa",
    "each": "ہر har",
    "last": "پچھلے گزشتہ گذشتہ pichle pichlay",
    "this": "اس رواں",
    "2": "دو",
    "3": "تین teen",
    "4": "چار char chaar",
    "6": "چھ",
    "year": "سال saal",
    "month": "مہینے مہینہ ماہ mahine mahina",
    "week": "ہفتے ہفتہ hafte hafta",
    "today": "آج aaj",
    "now": "ابھی اب abhi ab",
    "still": "تک tak",
    "issues": "مسئلے مسائل مسئلہ شکایات شکایتیں ایشوز ایشو masle maslay masail shikayat"
    " shikayatein",
    "reported": "رپورٹ درج report darj",
    "open": "اوپن کھلے کھلی khule",
    "delayed": "تاخیر لیٹ takheer",
    "resolved": "حل hal",
    "fixed": "ٹھیک theek",
    "repair": "مرمت marammat murammat",
    "cost": "خرچ خرچہ اخراجات لاگت پیسے پیسہ kharch kharcha paise paisa",
    "rooms": "کمرے کمروں کمرہ روم رومز kamre kamray kamron kamra",
    "labs": "لیب لیبز لیبارٹری",
    "building": "عمارت عمارتوں عمارتیں بلڈنگ بلڈنگز imarat",
    "department": "شعبے شعبہ شعبوں ڈیپارٹمنٹ shoba shobe",
    "show": "دکھائیں دکھاؤ دکھاؤں dikhao dikhaen dikhayein",
    "critical": "فوری ارجنٹ fori",
    "most": "زیادہ zyada ziada",
    "and": "اور aur",
    "in": "میں mein main",
    "on": "پر",
    "is": "ہے ہیں ہوا ہوئے ہوئی ہوئیں تھے تھا تھی گئے گئی گیا کیے"
    " کی کے کا کو سے نے وہ"
    " hai hain hua hue hui huay thay tha thi gaye gaya ka ke ki ko se ne jo wo woh",
    "me": "مجھے mujhe",
}
_BY_WORD = {word: english for english, known in _WORDS.items() for word in known.split()}
# Some Latin-letter words on the list are English words too ("main", "report"), so the list is
# used only for sentences that have one of these.
_MARKERS = frozenset(
    """kitne kitni kitnay kitna kis kaun konsi konse konsa kaunsi kaunsa hai hain masle maslay
    masail mein saal mahine hafte kharch kharcha dikhao dikhaen dikhayein""".split()
)


def is_urdu(text: str, markers: frozenset[str] = frozenset()) -> bool:
    """In Urdu letters, or with a Latin-letter word that only Urdu has."""
    said = set(re.findall(r"[^\W\d_]+", text.casefold()))
    return bool(_URDU_LETTERS.search(text) or (_MARKERS | markers) & said)


def word_by_word(text: str, phrases: dict[str, str], by_word: dict[str, str]) -> str:
    """Every word that is on a list in English, the others as they were. Given lists go first."""
    text, phrases, by_word = text.casefold(), _PHRASES | phrases, _BY_WORD | by_word
    for phrase in sorted(phrases, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(phrase)}(?!\w)", f" {phrases[phrase]} ", text)
    text = text.replace("؟", "?").replace("۔", ".").replace("،", ",")
    return " ".join(by_word.get(token, token) for token in _TOKEN.findall(text))


def in_english(question: str) -> str:
    """The question in words the rules know, or unchanged when it is not Urdu or not known."""
    if not is_urdu(question):
        return question
    text = word_by_word(question, {}, {})
    return question if _URDU_LETTERS.search(text) else text
