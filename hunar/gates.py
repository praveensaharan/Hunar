"""Code checks the model cannot talk its way past.

The model proposes, code proves, a person decides:
- an equipment tag must exist in the asset register;
- every answer cites sources a search actually returned;
- isolation is confirmed in the technician's own words, with the number the
  plant's way of isolating gives them (lock, permit or key), before any step
  on a live asset;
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


# ---------- lock-out confirmation, in the technician's own words ----------
# Python's \w splits Devanagari at vowel signs (लॉक -> ल, क), so a word here takes in the whole Devanagari and Tamil
# blocks. Punctuation is kept as a boundary.
_WORD = re.compile(r"[\wऀ-ॣ०-ॿ஀-௿]+|[,;:!?।॥]|\.(?!\d)")
_BREAK, _ZERO, _ASSET = "__break__", "__zero__", "__asset__"

# Tamil "pootu" (lock) is listed, not "pottu" (put): "lock pottachu" is "put the lock on".
_LOCK_WORDS = {"lock", "locks", "lok", "taala", "tala", "ताला", "लॉक", "லாக்", "லாக்கு",
               "pootu", "poottu", "பூட்டு", "பூட்டை"}
_ISOLATE_WORDS = {"isolate", "isolated", "isolation", "आइसोलेट", "ஐசோலேட்"}
_FILLERS = {"number", "no", "nambar", "numbar", "nmbr", "num", "ka", "ki", "ke", "wala", "waala", "vala", "mera", "meri",
            "my", "is", "hai", "नंबर", "का", "की", "वाला", "मेरा", "है", "நம்பர்", "என்"}
# Said right after "lock" or "isolate", these mean it is not done yet, or it is a question.
_NOT_DONE = {"nahi", "nahin", "nai", "nhi", "not", "yet", "haven", "hasn", "kaise", "kya", "kyun", "karun", "karu", "karoon",
             "karna", "karni", "karunga", "karungi", "karenge", "lagaun", "lagaunga", "lagaungi", "lagaoon", "lagana",
             "lagani", "lagao", "padega", "padegi", "should", "how", "agar", "if", "eppadi", "pannanum", "pannanuma",
             "podanum", "podanuma", "podu", "illa", "illai",
             "नहीं", "नही", "कैसे", "क्या", "करूं", "करूँ", "करना", "लगाना", "लगाऊं", "लगाऊँ", "लगाओ", "अगर",
             "எப்படி", "பண்ணனும்", "போடணும்", "போடு", "இல்லை"}
_NOT_DONE_PAIRS = {("laga", "do"), ("kar", "do"), ("लगा", "दो"), ("कर", "दो")}
# Said just before "lock" or "isolate", these make it a question.
_ASKING = {"how", "should", "kaise", "kya", "agar", "if", "eppadi", "कैसे", "क्या", "अगर", "எப்படி"}

_NAHI = r"(?:nahi|nahin|nai|nhi|नहीं|नही)"
# A failed try-start (or zero energy confirmed). Saying "isolate" or "try start" alone is not enough.
_START_FAILED = re.compile(
    r"(?:try[\s-]*)?(?:start|स्टार्ट)\s+" + _NAHI + r"(?!\s+(?:karna|karo|karenge|karunga|karungi|करना|करो))"
    r"(?:\s+(?:hua|hui|chala|chali|ho\s+raha|hota|हुआ|हुई|चला))?"
    r"|" + _NAHI + r"\s+(?:chala|chali|chalu\s+hua|चला|चली)|chalu\s+" + _NAHI + r"|चालू\s+नहीं"
    r"|\b(?:did|does|would|will)(?:n'?t|\s+not)\s+start|\bwon'?t\s+start|\bnot\s+start(?:ing|ed)?|\bno\s+start"
    # "the try-start failed" (the words Hunar asks for), "failed to start", Hinglish "start fail ho gaya"; not "fail hoga?"
    r"|\bstart\s+(?:has\s+|was\s+)?fail(?:ed|s)?\b(?!\s*(?:hoga|hogi|karega|karegi|\?))|\bfailed\s+to\s+start"
    r"|\bstart\s+(?:aagala|agala|aagalai|aagale)|\boa?dalai?\b|ஸ்டார்ட்\s*ஆகல|ஓடல"
    r"|zero\s+energy\s+(?:hai|confirmed|verified|check\s+kiya|check\s+kar\s+liya|ho\s+gaya|है)",
    re.I,
)


def _token_digits(token: str) -> str | None:
    if token.isdigit():
        return "".join(str(unicodedata.digit(c)) for c in token)
    return _DIGIT_WORDS.get(token)


def _digits(text: str) -> str:
    return "".join(d for t in _WORD.findall(unicodedata.normalize("NFKC", text or "").lower()) if (d := _token_digits(t)))


def _lockout_tokens(heard: str, assets, words=_LOCK_WORDS) -> list[str]:
    """The words of `heard`, with equipment tags, failed-start phrases and punctuation turned into markers."""
    t = unicodedata.normalize("NFKC", heard or "").lower()
    t = re.sub(r"\bno\.\s*", "no ", t)  # "lock no. 47"
    t = _START_FAILED.sub(f" {_ZERO} ", t)
    prefixes: dict[str, set[int]] = {}
    for tag in assets or ():
        m = re.match(r"([a-z]+)-(\d+)$", tag.lower())
        if m:
            prefixes.setdefault(m.group(1), set()).add(int(m.group(2)))
            t = re.sub(rf"(?<![a-z]){m.group(1)}[\s\-_]*0*{int(m.group(2))}(?!\d)", f" {_ASSET} ", t)
    # any other tag written as one word (p-109, cv204), so its digits never read as a lock number
    # (a proof word written onto its number, "ptw-2231" or "lok47", is split into the word and the number instead)
    t = re.sub(r"(?<![a-z])([a-z]{1,3})[\-_]?(\d{1,4})(?!\d)",
               lambda m: f" {m.group(1)} {m.group(2)} " if m.group(1) in words else f" {_ASSET} ", t)
    raw = [_BREAK if w in ",;:!?।॥." else w for w in _WORD.findall(t)]
    # a tag spelt out ("P one zero one")
    out, i = [], 0
    while i < len(raw):
        nums = prefixes.get(raw[i])
        if nums:
            j, ds = i + 1, ""
            while j < len(raw) and (d := _token_digits(raw[j])) is not None:
                ds, j = ds + d, j + 1
            if ds and int(ds) in nums:
                out.append(_ASSET)
                i = j
                continue
        out.append(raw[i])
        i += 1
    return out


def _lock_numbers(tokens: list[str], words=_LOCK_WORDS) -> set[str]:
    """Numbers said right next to the proof word, "lock" by default (before or after it, skipping "number", "ka"...)."""
    found = set()
    for i, tok in enumerate(tokens):
        if tok not in words:
            continue
        for step in (1, -1):
            j, ds = i + step, []
            while 0 <= j < len(tokens) and tokens[j] in _FILLERS:
                j += step
            while 0 <= j < len(tokens) and (d := _token_digits(tokens[j])) is not None:
                ds.append(d)
                j += step
            if ds:
                found.add("".join(ds if step > 0 else reversed(ds)))
    return found


def _not_done_yet(tokens: list[str], words=_LOCK_WORDS) -> bool:
    """A question, or "not yet", around the proof word ("lock") or "isolate"."""
    for i, tok in enumerate(tokens):
        if tok not in words and tok not in _ISOLATE_WORDS:
            continue
        after = []
        for t in tokens[i + 1 : i + 5]:
            if t in (_BREAK, _ZERO):
                break
            after.append(t)
        before = []
        for t in reversed(tokens[max(0, i - 3) : i]):
            if t in (_BREAK, _ZERO):
                break
            before.append(t)
        if any(t in _NOT_DONE for t in after) or any(t in _ASKING for t in before):
            return True
        if any(pair in _NOT_DONE_PAIRS for pair in zip(after, after[1:])):
            return True
    return False


# How a plant shows a machine is isolated, chosen at onboarding (plant.json "isolation"). How to isolate each machine is
# the plant's own [ISOLATE] steps; this is only the number the technician says once it is done, and the words heard
# around it. A plant set up before this was a choice uses a personal lock and a try-start.
ISOLATION_METHODS = {
    "lock": {"label": "Personal lock", "noun": "lock",
             "help": "Each technician puts their own numbered padlock and tag on the isolator.",
             "example": "Lock number 47 is on", "words": _LOCK_WORDS},
    "permit": {"label": "Permit to work", "noun": "permit",
               "help": "An authorised person isolates the machine and issues a numbered permit to work.",
               "example": "Permit number 2231", "words": {"permit", "permits", "parmit", "ptw", "परमिट", "பெர்மிட்", "பர்மிட்"}},
    "key": {"label": "Trapped key", "noun": "key",
            "help": "A key interlock: the isolator releases a numbered key, and the technician keeps it while they work.",
            "example": "I have key number 12", "words": {"key", "keys", "chabi", "chaabi", "chabhi", "chaabhi", "चाबी", "चाभी",
                                                       "saavi", "savi", "chaavi", "chavi", "சாவி", "சாவியை", "கீ"}},
}
DEFAULT_ISOLATION = {"method": "lock", "try_start": True}


def isolation_of(plant: dict | None) -> dict:
    """The plant's isolation proof, {method, try_start}, with the default for anything missing or unknown."""
    raw = (plant or {}).get("isolation") or {}
    method = raw.get("method") if raw.get("method") in ISOLATION_METHODS else DEFAULT_ISOLATION["method"]
    return {"method": method, "try_start": raw.get("try_start", True) is not False}


def proof_text(isolation: dict | None = None) -> str:
    """What the technician says to confirm, for "ask them to say ...": "their lock number and that the try-start failed"."""
    iso = isolation or DEFAULT_ISOLATION
    noun = ISOLATION_METHODS[iso["method"]]["noun"]
    return f"their {noun} number and that the try-start failed" if iso["try_start"] else f"their {noun} number"


ISOLATION_PROOF = proof_text(DEFAULT_ISOLATION)

# Hunar told them to isolate, in any of the five languages (technical words stay in English, or are transliterated).
_ISOLATION_TALK = re.compile(r"isolat|\block|\bloto\b|tag[\s-]?out|\bmcc\b|try[\s-]?start|permit|\bkey\b|"
                             r"\btaala\b|\bchaa?bh?i\b|\bpoott?u\b|\b(?:s|ch)aa?vi\b|"
                             r"आइसोलेट|लॉक|ताला|परमिट|चाबी|ஐசோலேட்|லாக்|பூட்டு|பெர்மிட்|சாவி", re.I)


def mentions_isolation(text: str) -> bool:
    return bool(_ISOLATION_TALK.search(text or ""))


def confirms_isolation(lock_number: str, heard: str, assets=None, isolation: dict | None = None) -> tuple[bool, str]:
    """The technician said, as done: this number next to the plant's proof word ("lock", "permit", "key"), and a failed
    try-start if the plant asks for one. `assets` (the tags in the register) keeps an equipment number from passing as
    a lock number."""
    iso = isolation or DEFAULT_ISOLATION
    noun, words = ISOLATION_METHODS[iso["method"]]["noun"], ISOLATION_METHODS[iso["method"]]["words"]
    want = _digits(lock_number)
    tokens = _lockout_tokens(heard, assets, words)
    if len(want) < 2 or want not in _lock_numbers(tokens, words):
        return False, f"the technician has not said this {noun} number; ask them to say \"{noun} number\" and their number"
    if iso["try_start"] and _ZERO not in tokens:
        return False, "the technician has not confirmed a failed try-start; ask them to try-start and confirm zero energy"
    if _not_done_yet(tokens, words):
        done = f"once the {noun} is in place" + (" and the try-start failed" if iso["try_start"] else "")
        return False, f"that sounds like a question or not done yet; ask them to confirm {done}"
    return True, "ok"


# ---------- citations ----------
def check_sources(ids: list[str], known: set[str], offered: set[str], earlier: set[str] = frozenset()) -> tuple[bool, str]:
    """`offered`: ids a search returned for the current question. `earlier`: ids returned for any question."""
    if not ids:
        return False, "cite at least one source id"
    unknown = [i for i in ids if i not in known]
    if unknown:
        return False, f"unknown source ids {unknown}; cite only ids returned by search"
    unseen = [i for i in ids if i not in offered]
    stale = [i for i in unseen if i in earlier]
    if stale:
        return False, (f"{stale} were found for an earlier question, not this one. Answer only the new question: "
                       "call research for it first, then cite what that returns")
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


# ---------- "let me check" with nothing after it ----------
_PROMISE = re.compile(
    r"check\s?kar|dekh(?:ta|ti|te)\s|dekh\s?rah|dekhta|let me (?:check|look|see)|one moment|checking|give me a (?:second|moment)|"
    r"\bpaak|\bpaar|\bparki|line par|ruk(?:iye|o)|wait|देखता|देखती|चेक कर|பார்க்கிற|பாக்குற|செக் பண்",
    re.I,
)


def promised_to_check(text: str) -> str | None:
    m = _PROMISE.search(text or "")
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
