"""Urdu words about broken things, in Urdu or Latin letters, with their English meaning.

A reading aid for small models and for the checks, not a translation: words outside the list
stay as they are, and the reporter's own words are always kept in the report.
"""

from app.assistant.spoken_codes import in_latin
from app.assistant.urdu import is_urdu, word_by_word

# Replaced before single words, longer phrases first.
_PHRASES = {
    # "do" means both "two" and "please do it".
    "کر دو": "please",
    "کر دیں": "please",
    "کروا دو": "please",
    "کروا دیں": "please",
    "کرا دیں": "please",
    "karwa do": "please",
    "karwa dein": "please",
    "kar do": "please",
    "kar dein": "please",
    "current lag": "electric shock",
    "current aa": "electric shock",
    "بند نہیں": "does not close",
    "band nahi": "does not close",
    "band nahin": "does not close",
    "کام نہیں": "not working",
    "kaam nahi": "not working",
    "kaam nahin": "not working",
    "kam nahi": "not working",
    "نہیں چل": "not working",
    "nahi chal": "not working",
    "چل نہیں": "not working",
    "chal nahi": "not working",
    "ٹیوب لائٹ": "tube light",
    "وائٹ بورڈ": "whiteboard",
    "اے سی": "AC",
}
_WORDS = {
    "fan": "پنکھا پنکھے فین pankha pankhay pankhe",
    "light": "لائٹ لائٹس بتی بلب batti",
    "electricity": "بجلی bijli",
    "socket": "ساکٹ",
    "switch": "سوئچ",
    "wire": "تار تاریں taar",
    "sparks": "چنگاری چنگاریاں اسپارک chingari",
    "electric shock": "کرنٹ",
    "smoke": "دھواں dhuan",
    "fire": "آگ aag",
    "dangerous": "خطرناک خطرہ khatarnak khatra",
    "water": "پانی pani paani",
    "leaking": "لیک ٹپک رس leak tapak",
    "tap": "نل ٹونٹی nal tonti",
    "pipe": "پائپ",
    "washroom": "واش واشروم باتھ ٹوائلٹ",
    "drain": "نالی گٹر nali gutter",
    "closed": "بند band",
    "door": "دروازہ دروازے darwaza darwaze",
    "window": "کھڑکی کھڑکیاں khirki",
    "lock": "تالا لاک tala",
    "glass": "شیشہ sheesha",
    "wall": "دیوار deewar",
    "ceiling": "چھت chhat",
    "floor": "فرش farsh",
    "chair": "کرسی کرسیاں kursi kursiyan",
    "table": "میز ٹیبل mez",
    "desk": "ڈیسک",
    "board": "بورڈ",
    "projector": "پروجیکٹر پراجیکٹر",
    "computer": "کمپیوٹر",
    "dirty": "گندا گندی گندگی ganda gandi gandagi",
    "cleaning": "صفائی safai",
    "noise": "شور آواز shor awaz awaaz",
    "broken": "خراب ٹوٹا ٹوٹی ٹوٹے ٹوٹ kharab toota tooti toote toot",
    "not": "نہیں نہ nahi nahin",
    "very": "بہت bohat bahut",
    "this": "یہ yeh ye",
    "please": "پلیز براہ مہربانی",
}
_BY_WORD = {word: english for english, known in _WORDS.items() for word in known.split()}
_BY_WORD["main"] = "main"  # "Main Building", not the other spelling of "mein"
_MARKERS = frozenset(
    """ka ki ko nahi nahin raha rahi rahe rahay gaya gayi gai hua hui huay kharab toota tooti toote
    lagi laga aag chingari dhuan khatra khatarnak""".split()
)


def has_urdu(said: str) -> bool:
    return is_urdu(said, _MARKERS)


def gloss(said: str) -> str:
    """English text as it was; Urdu word by word, as far as the list goes."""
    text = in_latin(said)
    return word_by_word(text, _PHRASES, _BY_WORD) if has_urdu(text) else text
