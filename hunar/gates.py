"""Code checks the model cannot talk its way past.

The model proposes, code proves, a person decides:
- an equipment tag must exist in the asset register;
- every answer cites sources a search actually returned;
- isolation (lock-out/tag-out) is confirmed in the technician's own words,
  with their lock number, before any step on a live asset;
- a work order is raised only after the model read it back aloud and the
  technician said yes.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_STRIP = re.compile(r"[\s\W_]+", re.UNICODE)


def normalize(text: str) -> str:
    return _STRIP.sub("", unicodedata.normalize("NFKC", text or "").lower())


# ---------- equipment tags ----------
_TAG = re.compile(r"^([a-z]{1,3})[\s\-_]*0*(\d{1,4})$", re.I)


def canonical_tag(raw: str) -> str | None:
    """'p 101', 'P101', 'p-101' -> 'P-101'."""
    m = _TAG.match((raw or "").strip())
    if not m:
        return None
    return f"{m.group(1).upper()}-{int(m.group(2)):03d}" if len(m.group(2)) <= 3 else f"{m.group(1).upper()}-{m.group(2)}"


def find_asset(raw: str, assets: dict[str, dict]) -> tuple[dict | None, list[str]]:
    tag = canonical_tag(raw)
    if tag and tag in assets:
        return assets[tag], []
    digits = re.sub(r"\D", "", raw or "")
    near = [t for t in assets if digits and digits in t] or list(assets)
    return None, near[:5]


# ---------- numbers spoken in Hindi, Tamil or English ----------
_DIGIT_WORDS = {
    # English
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9",
    # Hindi (romanised and Devanagari)
    "shunya": "0", "ek": "1", "do": "2", "teen": "3", "char": "4", "chaar": "4", "paanch": "5", "panch": "5",
    "chhe": "6", "chheh": "6", "che": "6", "saat": "7", "sat": "7", "aath": "8", "nau": "9", "no": None,
    "शून्य": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5", "छह": "6", "छः": "6",
    "सात": "7", "आठ": "8", "नौ": "9",
    # Tamil (romanised and script)
    "poojyam": "0", "onnu": "1", "ondru": "1", "rendu": "2", "irandu": "2", "moonu": "3", "moondru": "3",
    "naalu": "4", "naangu": "4", "anju": "5", "ainthu": "5", "aaru": "6", "ezhu": "7", "ettu": "8", "onbadhu": "9",
    "ஒன்று": "1", "இரண்டு": "2", "மூன்று": "3", "நான்கு": "4", "ஐந்து": "5", "ஆறு": "6", "ஏழு": "7", "எட்டு": "8", "ஒன்பது": "9",
}


def digits_spoken(text: str) -> str:
    """All digits in a transcript, with native digits and digit words converted, in order."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    out = []
    for token in re.findall(r"\w+", t):
        if token.isdigit():
            out.append("".join(str(unicodedata.digit(c)) for c in token))
        else:
            d = _DIGIT_WORDS.get(token)
            if d:
                out.append(d)
    return "".join(out)


def said_number(number: str, heard: str) -> bool:
    want = re.sub(r"\D", "", unicodedata.normalize("NFKC", number or ""))
    return len(want) >= 2 and want in digits_spoken(heard)


# ---------- yes / no in Hinglish, Tamil, Tanglish, English ----------
_YES = re.compile(
    r"\b(haan|haa|ha|han|ji haan|yes|yeah|yep|ok|okay|theek|thik|kar do|bana do|raise karo|confirm|sari|seri|aamaa|aama|amam|podu|pannunga)\b"
    r"|हाँ|हां|ठीक|कर दो|बना दो|சரி|ஆமா|ஆமாம்|பண்ணுங்க",
    re.I,
)
_NO = re.compile(
    r"\b(no|nahi|nahin|nai|mat|ruko|wait|stop|cancel|don't|dont|not now|illa|illai|vendaam|venam|vendam)\b"
    r"|नहीं|मत|रुको|இல்லை|வேண்டாம்|வேணாம்",
    re.I,
)


def is_yes(text: str) -> bool:
    return bool(_YES.search(text or "")) and not _NO.search(text or "")


# Words a technician uses when confirming isolation and zero energy.
_ZERO_ENERGY = re.compile(
    r"zero energy|try[- ]?start|start nahi|start nahin|nahi chala|nahi hua|didn'?t start|not start|no start|"
    r"isolate|isolated|lock laga|lock lagaya|lock lag|lock kar|locked|tag laga|lock pott|lock potta|"
    r"start aagala|start agala|odala|ஓடல|லாக்|ஐசோலேட்|लॉक|आइसोलेट|स्टार्ट नहीं",
    re.I,
)


def confirms_isolation(lock_number: str, heard: str) -> tuple[bool, str]:
    if not said_number(lock_number, heard):
        return False, "the technician has not said this lock number; ask them to say their lock number"
    if not _ZERO_ENERGY.search(heard or ""):
        return False, "the technician has not confirmed isolation and a failed try-start; ask them to confirm zero energy"
    return True, "ok"


# ---------- citations ----------
def check_sources(ids: list[str], known: set[str], offered: set[str]) -> tuple[bool, str]:
    if not ids:
        return False, "cite at least one source id"
    unknown = [i for i in ids if i not in known]
    if unknown:
        return False, f"unknown source ids {unknown}; cite only ids returned by search"
    unseen = [i for i in ids if i not in offered]
    if unseen:
        return False, f"{unseen} were not returned by a search in this conversation; search first"
    return True, "ok"


GROUNDING_TOOLS = {"cite", "check_spares", "lookup_asset", "get_steps", "draft_work_order", "confirm_work_order",
                   "confirm_isolation", "capture_learning", "cancel_work_order", "escalate_to_senior", "search_history"}


# Telling someone to isolate first is never unsafe advice, so it isn't flagged.
_SAFETY_PROMPT = re.compile(r"isolat|lock[- ]?out|loto|lock number|try[- ]?start|आइसोलेट|லாக்", re.I)


def is_uncited_answer(model_text: str, tools: list[str]) -> bool:
    """Spoken technical content with no tool behind it in this exchange."""
    if GROUNDING_TOOLS.intersection(tools) or _SAFETY_PROMPT.search(model_text or ""):
        return False
    return len(normalize(model_text)) >= 60


# ---------- quotes (for captured learnings) ----------
# Speech-to-text may write Hinglish in Devanagari ("बोल्ट लूज़") while the model quotes it in Latin
# ("bolt loose"), so quotes are also compared as a rough consonant skeleton of both scripts.
_DEVA = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l", "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e",
    "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "",
}


def skeleton(text: str) -> str:
    t = unicodedata.normalize("NFC", text or "")
    t = "".join(_DEVA.get(ch, ch) for ch in t)
    t = re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", t).lower())
    t = t.replace("w", "v").replace("z", "j").replace("ph", "f").replace("q", "k").replace("x", "ks").replace("c", "k")
    t = re.sub(r"[aeiouyh]", "", t)  # vowels and aspiration are spelt every which way in Hinglish
    return re.sub(r"(.)\1+", r"\1", t)


def _window_score(q: str, h: str) -> float:
    if not q or not h:
        return 0.0
    if q in h:
        return 1.0
    n = len(q)
    if len(h) <= n:
        return SequenceMatcher(None, q, h, autojunk=False).ratio()
    best = 0.0
    for i in range(0, len(h) - n + 1, max(1, n // 8)):
        best = max(best, SequenceMatcher(None, q, h[i : i + n], autojunk=False).ratio())
    return best


def quote_score(quote: str, heard: str) -> float:
    return max(_window_score(normalize(quote), normalize(heard)), _window_score(skeleton(quote), skeleton(heard)))


def check_quote(quote: str, heard: str, threshold: float = 0.7) -> tuple[bool, str, float]:
    if len(normalize(quote)) < 10:
        return False, "quote is too short; use the technician's own full sentence", 0.0
    s = quote_score(quote, heard)
    if s < threshold:
        return False, "quote not found in what the technician said; do not paraphrase", s
    return True, "ok", s


# ---------- danger words: stop first, ask questions later ----------
_DANGER = re.compile(
    r"\bburning\b|\bburnt\b|\bjal(?:ne|ti|ta|a|i)\b|\bdhu(?:a|aa|an|aan|wan)\b|\bsmoke\b|\bspark(?:s|ing)?\b|\bchingari\b|"
    r"\bcurrent\s+lag|\bshock\b|\bchot\s+lag|\binjur|\bbleed|\bkhoon\b|\baag\b|\bfire\b|\bgas\s+leak|"
    r"धुआ|धुआं|जल\s?रहा|जलने|चिंगारी|करंट|आग|चोट|"
    r"புகை|தீ\s|ஷாக்|எரியுது|எரிகிற",
    re.I,
)


def danger_words(text: str) -> str | None:
    """The first danger phrase in what the technician said, or None."""
    m = _DANGER.search(text or "")
    return m.group(0) if m else None


# ---------- cancelling an order ----------
_CANCEL = re.compile(
    r"\bcancel\b|\bradd\b|\bhatao\b|\bhata do\b|\bmat banao\b|\bnahi chahiye\b|\bvend?aam\b|\bvenam\b|\bwithdraw\b|"
    r"रद्द|कैंसल|हटा दो|வேண்டாம்|கேன்சல்",
    re.I,
)


def says_cancel(text: str) -> bool:
    return bool(_CANCEL.search(text or ""))


# ---------- read-back ----------
def read_back_spoken(model_text: str, asset_tag: str) -> bool:
    """The model must have said the asset number aloud in its read-back."""
    digits = re.sub(r"\D", "", asset_tag or "")
    return bool(digits) and digits in digits_spoken(model_text)


def overlap(a: str, b: str) -> float:
    """Word overlap for English SOP search (ids and numbers count)."""
    wa = set(re.findall(r"[a-z0-9]+", (a or "").lower())) - _STOP
    wb = set(re.findall(r"[a-z0-9]+", (b or "").lower())) - _STOP
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa)


_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "it", "at", "by", "with", "from", "kya", "hai", "ka", "ki", "ke", "mein"}
