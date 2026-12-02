"""Bringing a new plant onto Hunar: the plant, its people and machines, its SOPs, a Jira project, then live.

A plant being onboarded is one folder, data/plants/<id>/:
  onboarding.json  the wizard's state, saved after every step (status "draft", then "live")
  docs/            every uploaded file, as it came
  seed/            written at go-live in exactly the shape of seed/ (plant.json, people.json, assets.json, sops/*.md,
                   spares.json, history.json, manuals.json), so a new plant runs on the same code and the same gates
  state/           the live plant's runtime data (work orders, know-how, alerts, events, clips), as data/ is for the sample

"The model proposes, code proves, a person decides" holds here too. Hunar reads each SOP and suggests which step
isolates the machine and which steps need lock-out first; a senior of the plant checks those marks on every SOP, and
the plant can't go live until they have. Changing the marks, or the machine an SOP applies to, clears that check.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import secrets
import shutil
import threading
import time
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePath
from xml.etree import ElementTree

from . import gates, roles
from .manuals import HANDS_ON

MAX_PLANTS = 25
MAX_DOCS = 60
MAX_DOC_BYTES = 15_000_000
MAX_TABLE_BYTES = 2_000_000
MAX_STEPS = 60
MAX_PEOPLE = 200
MAX_ASSETS = 500
DOC_TYPES = (".pdf", ".docx", ".md", ".markdown", ".txt")
TABLE_TYPES = (".csv", ".tsv", ".txt", ".xlsx")
LANGUAGES = ("Hinglish", "Hindi", "Tamil", "Tanglish", "English")  # what Hunar speaks and is tested in today
INDUSTRIES = ("Cement", "Steel", "Power", "Chemicals", "Pharma", "Food and beverage", "Paper", "Mining", "Oil and gas",
              "Automotive", "Other")
CRITICALITY = ("A", "B", "C")
STATES = ("running", "standby", "stopped")
STEPS = ("plant", "people", "equipment", "documents", "jira", "live")

PLANT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
JIRA_KEY = re.compile(r"^[A-Z][A-Z0-9]{1,9}$")
_STOP_WORDS = {"the", "and", "of", "pvt", "private", "ltd", "limited", "llp", "inc", "co", "company", "plant", "works", "unit"}


class Invalid(ValueError):
    """A request the wizard can't accept. `errors` lists each problem, for the screen."""

    def __init__(self, message: str, errors: list[str] | None = None):
        super().__init__(message)
        self.message = message
        self.errors = errors or []


class NotFound(LookupError):
    pass


def _now() -> float:
    return time.time()


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()


def slug(name: str) -> str:
    """'Shree Cement, Beawar Line 3' -> 'shree-cement-beawar-line-3'."""
    s = re.sub(r"[^a-z0-9]+", "-", _fold(name).lower()).strip("-")[:40].strip("-")
    return s or f"plant-{secrets.token_hex(2)}"


def suggest_key(name: str) -> str:
    """A Jira project key from the plant's name: the initials of its words, two to four letters."""
    words = [w for w in re.findall(r"[A-Za-z]+", _fold(name)) if w.lower() not in _STOP_WORDS]
    key = "".join(w[0] for w in words)[:4].upper()
    if len(key) < 2 and words:
        key = words[0][:3].upper()  # one word: its first three letters
    return key if len(key) >= 2 else "PLT"


def _text(value, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


# ---------------------------------------------------------------- the plant, its people and its machines

def clean_profile(data: dict, jira_key_locked: str | None = None) -> dict:
    errors = []
    plant = _text(data.get("plant"), 80)
    if len(plant) < 2:
        errors.append("Give the plant a name, for example “Shree Cement, Beawar Line 3”.")
    key = _text(data.get("key"), 10).upper()
    if not JIRA_KEY.match(key):
        errors.append("The work-order key is 2 to 10 capital letters or digits and starts with a letter, like SCB or LINE3.")
    elif jira_key_locked and key != jira_key_locked:
        errors.append(f"The Jira project {jira_key_locked} already exists for this plant, so its key can't change now.")
    langs = [x for x in LANGUAGES if x in (data.get("languages") or [])]
    if not langs:
        errors.append("Pick at least one language spoken on the floor.")
    industry = _text(data.get("industry"), 40)
    iso = data.get("isolation") or gates.DEFAULT_ISOLATION
    if not isinstance(iso, dict) or iso.get("method") not in gates.ISOLATION_METHODS:
        errors.append("Pick how a technician shows a machine is isolated: "
                      f"{', '.join(m['label'].lower() for m in gates.ISOLATION_METHODS.values())}.")
    if errors:
        raise Invalid("Check the plant details.", errors)
    return {"plant": plant, "site": _text(data.get("site"), 80), "industry": industry, "languages": langs, "key": key,
            "isolation": {"method": iso["method"], "try_start": iso.get("try_start", True) is not False}}


def isolation_summary(profile: dict) -> str:
    """How the plant shows a machine is isolated, in a few words: "permit number + try-start"."""
    iso = gates.isolation_of(profile)
    return f"{gates.ISOLATION_METHODS[iso['method']]['noun']} number" + (" + try-start" if iso["try_start"] else "")


def clean_people(rows: list, old: list[dict] | None = None) -> list[dict]:
    if not isinstance(rows, list):
        raise Invalid("Send the people as a list.")
    if len(rows) > MAX_PEOPLE:
        raise Invalid(f"At most {MAX_PEOPLE} people for now.")
    errors, out, used = [], [], set()
    known = {p["id"]: p for p in old or []}
    for i, r in enumerate(rows, start=1):
        name = _text((r or {}).get("name"), 60)
        role = (r or {}).get("role")
        if not name and not role:
            continue
        if not name:
            errors.append(f"Row {i}: add the person's name.")
            continue
        if role not in roles.ROLES:
            errors.append(f"{name}: pick a role ({', '.join(roles.LABELS[x].lower() for x in roles.ROLES)}).")
            continue
        pid = r.get("id") if r.get("id") in known and r.get("id") not in used else slug(name).replace("-", "")[:24] or "person"
        base, n = pid, 2
        while pid in used:
            pid, n = f"{base}{n}", n + 1
        used.add(pid)
        out.append({"id": pid, "name": name, "role": role, "honorific": _text(r.get("honorific"), 12)})
    if errors:
        raise Invalid("Check the people.", errors)
    return out


def people_problems(people: list[dict]) -> list[str]:
    have = {p["role"] for p in people}
    out = []
    if "senior" not in have:
        out.append("a senior technician, who approves know-how and checks each SOP's lock-out marks")
    if "supervisor" not in have:
        out.append("a shift supervisor, who approves routed work orders")
    if not have & {"technician", "trainee"}:
        out.append("at least one technician or trainee, who speaks to Hunar on the floor")
    return out


def clean_assets(rows: list) -> list[dict]:
    if not isinstance(rows, list):
        raise Invalid("Send the equipment as a list.")
    if len(rows) > MAX_ASSETS:
        raise Invalid(f"At most {MAX_ASSETS} machines for now.")
    errors, out, seen = [], [], set()
    for i, r in enumerate(rows, start=1):
        try:
            a = clean_asset(r or {})
        except Invalid as e:
            if e.errors != ["empty"]:
                errors.extend(f"Row {i}: {x}" for x in e.errors)
            continue
        if a["tag"] in seen:
            errors.append(f"Row {i}: {a['tag']} is listed twice.")
            continue
        seen.add(a["tag"])
        out.append(a)
    if errors:
        raise Invalid("Check the equipment list.", errors)
    return out


def clean_asset(r: dict) -> dict:
    raw = _text(r.get("tag"), 20)
    name, kind = _text(r.get("name"), 80), _text(r.get("type"), 80)
    if not (raw or name or kind):
        raise Invalid("empty", ["empty"])
    errors = []
    tag = gates.canonical_tag(raw)
    if not tag:
        errors.append(f"“{raw or '(no tag)'}” isn't a tag Hunar can hear reliably. Use 1 to 3 letters and up to 4 digits, "
                      "like P-101 or CV-204.")
    if not name:
        errors.append(f"{tag or raw or 'This machine'}: add its name, like “Cooling water pump”.")
    if not kind:
        errors.append(f"{tag or raw or 'This machine'}: add its type, like “Centrifugal pump, 45 kW”. Hunar uses it to "
                      "pick the right makers' manuals.")
    crit = _text(r.get("criticality"), 1).upper() or "B"
    if crit not in CRITICALITY:
        errors.append(f"{tag or raw}: criticality is A, B or C.")
    state = _text(r.get("state"), 10).lower() or "running"
    if state not in STATES:
        errors.append(f"{tag or raw}: state is running, standby or stopped.")
    if errors:
        raise Invalid("Check this machine.", errors)
    return {"tag": tag, "name": name, "type": kind, "area": _text(r.get("area"), 60), "state": state, "criticality": crit}


_COLUMNS = {
    "tag": ("tag", "tag no", "tag number", "asset", "asset tag", "equipment tag", "equipment no", "equipment number", "id"),
    "name": ("name", "equipment", "equipment name", "description", "asset name", "machine"),
    "type": ("type", "equipment type", "class", "model", "specification", "spec"),
    "area": ("area", "location", "section", "plant area", "department"),
    "criticality": ("criticality", "crit", "abc", "abc class", "category"),
    "state": ("state", "status", "duty"),
}


def _header_map(header: list[str]) -> dict[int, str]:
    out = {}
    for i, h in enumerate(header):
        h = re.sub(r"[^a-z ]+", " ", (h or "").lower()).strip()
        h = " ".join(h.split())
        for field, names in _COLUMNS.items():
            if h in names and field not in out.values():
                out[i] = field
                break
    return out


MAX_UNZIPPED = 40_000_000  # a Word or Excel file is a zip: refuse one that would expand past this (a zip bomb)


def _unzip(z: zipfile.ZipFile, name: str) -> bytes:
    if z.getinfo(name).file_size > MAX_UNZIPPED:
        raise Invalid("That file is too large inside. Save it again without embedded pictures and upload it.")
    return z.read(name)


def _xlsx_rows(data: bytes) -> list[list[str]]:
    """The first worksheet of an .xlsx file as rows of text (no formatting, no formulas: their cached values)."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(_unzip(z, "xl/sharedStrings.xml")).iter(f"{ns}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{ns}t")))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        sheet = ElementTree.fromstring(_unzip(z, sheets[0]))
    except (zipfile.BadZipFile, KeyError, IndexError, ElementTree.ParseError):
        raise Invalid("That Excel file couldn't be read. Save it again as .xlsx or .csv and upload it.")
    rows = []
    for row in sheet.iter(f"{ns}row"):
        cells: dict[int, str] = {}
        for c in row.iter(f"{ns}c"):
            col = 0
            for ch in re.match(r"[A-Z]+", c.get("r", "A")).group(0):
                col = col * 26 + ord(ch) - 64
            v = c.find(f"{ns}v")
            if c.get("t") == "s" and v is not None:
                val = shared[int(v.text)] if v.text and int(v.text) < len(shared) else ""
            elif c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter(f"{ns}t"))
            else:
                val = v.text if v is not None and v.text else ""
                if re.fullmatch(r"-?\d+\.0", val):
                    val = val[:-2]
            cells[col - 1] = val
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def read_table(filename: str, data: bytes) -> list[list[str]]:
    ext = PurePath(filename or "").suffix.lower()
    if ext not in TABLE_TYPES:
        raise Invalid("Upload the equipment list as .csv or .xlsx.")
    if len(data) > MAX_TABLE_BYTES:
        raise Invalid("That file is over 2 MB. Upload only the equipment list.")
    if ext == ".xlsx":
        return _xlsx_rows(data)
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel_tab if ext == ".tsv" else csv.excel
    return [row for row in csv.reader(io.StringIO(text), dialect)]


def import_assets(filename: str, data: bytes) -> dict:
    """An equipment list from CSV or Excel -> {rows: the machines it holds, skipped: why other lines were left out}.
    Nothing is saved: the wizard shows the rows, and saves them with the rest of the list."""
    table = [r for r in read_table(filename, data) if any((c or "").strip() for c in r)]
    if not table:
        raise Invalid("That file is empty.")
    head_at = next((i for i, r in enumerate(table[:10]) if {"tag", "name"} <= set(_header_map(r).values())), None)
    if head_at is None:
        raise Invalid("Hunar couldn't find the columns. The first row needs headings: tag, name, type, area, criticality, "
                      "state (only tag, name and type are required).")
    cols = _header_map(table[head_at])
    rows, skipped, seen = [], [], set()
    for line, r in enumerate(table[head_at + 1:], start=head_at + 2):
        raw = {field: (r[i] if i < len(r) else "") for i, field in cols.items()}
        try:
            a = clean_asset(raw)
        except Invalid as e:
            if e.errors != ["empty"]:
                skipped.append(f"Line {line}: {' '.join(e.errors)}")
            continue
        if a["tag"] in seen:
            skipped.append(f"Line {line}: {a['tag']} appears twice; the first one is kept.")
            continue
        seen.add(a["tag"])
        rows.append(a)
    if len(rows) > MAX_ASSETS:
        raise Invalid(f"At most {MAX_ASSETS} machines for now.")
    return {"rows": rows, "skipped": skipped}


# ---------------------------------------------------------------- documents: the text out of a PDF, Word or text file

def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _pdf_text(data: bytes) -> tuple[str, int]:
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Invalid("This PDF has a password. Upload a copy without one.")
        pages = [p.extract_text() or "" for p in reader.pages[:300]]
    except Invalid:
        raise
    except Exception:
        raise Invalid("This PDF couldn't be read. Export it from the original document again and upload it.")
    return "\n".join(pages), len(reader.pages)


def _docx_text(data: bytes) -> str:
    """The paragraphs of a Word file. Word's own list numbering isn't in the text, so it is written back in
    ("1.", "2.", "2.1"), and headings get a "#", so the SOP reads the same as a Markdown one."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root = ElementTree.fromstring(_unzip(z, "word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        raise Invalid("This Word file couldn't be opened. Save it again as .docx and upload it.")
    lines, counts = [], {}
    for p in root.iter(f"{w}p"):
        text = "".join((t.text or "") if t.tag == f"{w}t" else " " for t in p.iter() if t.tag in (f"{w}t", f"{w}tab")).strip()
        if not text:
            lines.append("")
            continue
        ppr = p.find(f"{w}pPr")
        style = ""
        num = None
        if ppr is not None:
            st = ppr.find(f"{w}pStyle")
            style = (st.get(f"{w}val") or "").lower() if st is not None else ""
            num = ppr.find(f"{w}numPr")
        if style.startswith("heading") or style == "title":
            lines.append(f"# {text}")
        elif num is not None or style.startswith("list"):
            nid = num.find(f"{w}numId") if num is not None else None
            lvl = num.find(f"{w}ilvl") if num is not None else None
            key = nid.get(f"{w}val") if nid is not None else "list"
            level = min(int(lvl.get(f"{w}val") or 0), 2) if lvl is not None else 0
            c = counts.setdefault(key, [0, 0, 0])
            c[level] += 1
            for deeper in range(level + 1, 3):
                c[deeper] = 0
            label = ".".join(str(x or 1) for x in c[:level + 1])
            lines.append(f"{label}{'.' if level == 0 else ''} {text}")
        else:
            lines.append(text)
    return "\n".join(lines)


def extract_text(filename: str, data: bytes) -> tuple[str, int | None]:
    """(the document's text, its page count for a PDF)."""
    ext = PurePath(filename or "").suffix.lower()
    if ext == ".pdf":
        return _pdf_text(data)
    if ext == ".docx":
        return _docx_text(data), None
    if ext in (".md", ".markdown", ".txt"):
        return _decode(data), None
    raise Invalid("Upload SOPs as PDF, Word (.docx), Markdown or text files.")


# ---------------------------------------------------------------- an SOP: its id, title, machine and numbered steps

# The step that isolates the machine, and the step that gives it back. Everything between them is hands-on work on a
# stopped, locked machine, which Hunar withholds until the technician confirms their own lock.
ISOLATE = re.compile(
    r"\b(?:isolat\w*|lock[\s-]?out|loto|tag[\s-]?out|(?:apply|put on|fit|attach) (?:your |the |a )?(?:personal )?(?:lock|padlock)s?|"
    r"zero energy|try[\s-]?start|de-?energi[sz]\w*|rack(?:ed)? out)\b", re.I)
RESTORE = re.compile(
    r"\b(?:remove (?:your|the|all|each) (?:personal )?locks?|de-?isolat\w*|restor\w*|return(?:ed)? (?:it )?to service|"
    r"before start-?up|start-?up|re-?start\w*|start the (?:pump|conveyor|belt|equipment|machine|motor|compressor|fan|unit)|"
    r"run the \w+|raise a work order|record (?:the |your |all )?findings|hand(?:ed)? (?:it )?(?:back|over))\b", re.I)
LOCKOUT_SUBJECT = re.compile(r"\b(?:lock[\s-]?out|loto|tag[\s-]?out|energy isolation|isolation procedure)\b", re.I)

_MD_HEAD = re.compile(r"^\s{0,3}#{1,6}\s+(.*\S)\s*$")
_DOC_ID = re.compile(r"^(?=[A-Z0-9/_-]*\d)[A-Z]{2,6}(?:[-_/][A-Z0-9]{1,8}){1,4}$")
_DOC_NO = re.compile(r"\b(?:document|doc|sop)\.?\s*(?:no|number|id|ref(?:erence)?)\.?\s*[:\-]?\s*([A-Z][A-Z0-9/_-]{2,40})", re.I)
_APPLIES = re.compile(r"\b(?:applies|applicable)\s+to\b\s*[:\-–]?\s*([^\n]+)|^\s*(?:equipment(?:\s+tag)?|tag\s+no\.?|asset)\s*[:\-–]\s*([^\n]+)",
                      re.I | re.M)
_TITLE = re.compile(r"^\s*(?:title|subject)\s*[:\-–]\s*(\S.{2,})$", re.I)
_TAG_IN_TEXT = re.compile(r"\b([A-Za-z]{1,3})[\s-]?(\d{2,4})\b")
_PROC = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\d{1,2}(?:\.\d{1,2})?[.)]?\s*)?(?:job\s+|work\s+|the\s+)?(?:steps?|procedure|method(?: of work)?|"
                   r"instructions?|sequence(?: of operations)?|activities)\s*:?\s*$", re.I)
_END = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\d{1,2}[.)]?\s*)?(?:records?|references?|related documents?|revision(?: history)?|"
                  r"abbreviations|definitions|appendix|annex(?:ure)?|approvals?|document control|change history|"
                  r"attachments?|distribution)\b[^.]{0,40}$", re.I)
_SECTION = re.compile(r"^(?:purpose|scope|objectives?|responsibilit(?:y|ies)|definitions?|references?|abbreviations|"
                      r"records?|procedure|safety(?: precautions)?|ppe|tools(?: required)?|materials?|distribution|"
                      r"revision history|attachments?|frequency|general|introduction)\W*$", re.I)
_STEP = re.compile(r"^(?:step\s*(\d{1,3})\s*[.:)\-]?|(\d{1,3}(?:\.\d{1,3}){1,2})\.?|(\d{1,3})[.)])\s*(\S.*)$", re.I)
_UNIT = re.compile(r"^(?:mm|cm|m|km|um|µm|°|deg|bar|psi|kpa|mpa|kw|hp|v|a|hz|rpm|kg|g|t|l|ml|%|s|sec|min|h|hrs?)\b", re.I)
_BULLET = re.compile(r"^[-*•▪●–]\s+(\S.*)$")
_MARK_PREFIX = re.compile(r"^\[(LOTO|ISOLATE)\]\s*", re.I)
_MARK_SUFFIX = re.compile(r"\s*\b(LOCK-OUT REQUIRED|ISOLATION STEP)\s*$")
_LIGATURES = re.compile("[ﬀ-ﬆ]")


def _register_tags(text: str, assets: dict) -> list[str]:
    out = []
    for m in _TAG_IN_TEXT.finditer(text or ""):
        tag = gates.canonical_tag(f"{m.group(1)}-{m.group(2)}")
        if tag and tag in assets:
            out.append(tag)
    return out


def _safe_id(raw: str, taken) -> str:
    base = re.sub(r"[^A-Z0-9]+", "-", _fold(raw).upper()).strip("-")[:40].strip("-") or "SOP"
    sid, n = base, 2
    while sid in taken:
        sid, n = f"{base}-{n}", n + 1
    return sid


def _step_match(line: str):
    m = _STEP.match(line)
    if not m:
        return None
    label = m.group(1) or m.group(2) or m.group(3)
    text = m.group(4).strip()
    if m.group(2):  # 4.1 or 4.1.2: not a wrapped number such as "0.05 mm" or "7.1 mm/s"
        if label.split(".")[0] == "0" or _UNIT.match(text) or not text[:1].isalpha():
            return None
    return label, text


def suggest_marks(title: str, steps: list[dict]) -> None:
    """Mark the isolation step and the lock-out steps after it, in place. A suggestion only: a senior checks it."""
    for st in steps:
        st["isolate"] = st["loto"] = False
    if LOCKOUT_SUBJECT.search(title or ""):
        return  # the lock-out procedure itself: every step must be readable before anything is isolated
    state = "before"
    for st in steps:
        text = st["text"]
        if state in ("before", "restored"):
            if ISOLATE.search(text):
                st["isolate"], state = True, "isolating"
        elif state == "isolating" and ISOLATE.search(text) and not HANDS_ON.search(text):
            st["isolate"] = True  # lock, tag, try-start in separate steps: all part of isolating
        elif RESTORE.search(text):
            state = "restored"
        else:
            st["loto"], state = True, "isolated"


def parse_sop(text: str, filename: str, assets: dict, taken=()) -> dict:
    """The text of one SOP -> {id, title, applies, steps: [{n, text, isolate, loto}], marks, notes}.

    marks is "document" when the file carried its own marks ([ISOLATE]/[LOTO], or Hunar's own LOCK-OUT REQUIRED
    labels), "suggested" when Hunar suggested them, and "none" when no step needs lock-out."""
    text = _LIGATURES.sub(lambda m: unicodedata.normalize("NFKC", m.group(0)), text or "")  # PDF "ﬁ" -> "fi"
    lines = [x.replace(" ", " ").rstrip() for x in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    notes: list[str] = []
    stem = PurePath(filename or "sop").stem

    # id and title: a Markdown heading, a "Title:" line, a line near the top that starts with a document number, or
    # the file name
    title_line = next((m.group(1) for x in lines if (m := _MD_HEAD.match(x))), "")
    titled = next((m.group(1).strip() for x in lines[:30] if (m := _TITLE.match(x))), "")
    if titled and not title_line:
        title_line = titled
    if not title_line:
        for i, x in enumerate(lines[:20]):
            tok = x.strip().split(" ", 1)[0]
            if _DOC_ID.match(tok) and gates.canonical_tag(tok) not in assets and len(x.split()) > 1:
                title_line = x.strip()
                for nxt in lines[i + 1:i + 3]:  # a long title wraps onto the next line in a PDF
                    if nxt.strip()[:1].islower() and len(nxt.split()) <= 8:
                        title_line += " " + nxt.strip()
                    else:
                        break
                break
    tok, _, rest = title_line.partition(" ")
    sop_id = tok if _DOC_ID.match(tok) and gates.canonical_tag(tok) not in assets else ""
    title = (rest if sop_id else title_line).strip(" :-–—")
    if not sop_id and (m := _DOC_NO.search(text or "")):
        sop_id = m.group(1)
    if not title:
        title = next((x.strip() for x in lines if len(x.split()) >= 2 and not _APPLIES.search(x) and "·" not in x),
                     stem.replace("_", " ").replace("-", " "))
    title = _text(title, 120)
    sop_id = _safe_id(sop_id or f"SOP-{stem}", set(taken))

    # the machine it applies to: an "Applies to" line, else the one machine in the title, else the one it mentions most
    applies, said_tags, said_all = "all", [], False
    if m := _APPLIES.search(text):
        said = (m.group(1) or m.group(2) or "").strip()
        said_tags = _register_tags(said, assets)
        said_all = bool(re.match(r"(?:all\b|any\b|every\b|general)", said, re.I))
        if not said_tags and _TAG_IN_TEXT.search(said):  # it names a tag, but not one in the equipment list
            notes.append(f"It says it applies to “{_text(said, 40)}”, which isn't in the equipment list. Pick the machine.")
    in_title = list(dict.fromkeys(_register_tags(title, assets)))
    if said_tags:
        applies = said_tags[0]
    elif len(in_title) == 1:
        applies = in_title[0]
    elif not said_all:
        mentioned = _register_tags(text, assets)
        if mentioned:
            counts = {t: mentioned.count(t) for t in dict.fromkeys(mentioned)}
            best = sorted(counts, key=lambda t: -counts[t])
            if len(best) == 1 or counts[best[0]] > counts[best[1]]:
                applies = best[0]
                if len(best) > 1:
                    notes.append(f"It mentions {', '.join(best[:4])}. Hunar picked {applies}, which it mentions most: check it.")
            else:
                notes.append(f"It mentions {', '.join(best[:4])} equally. Pick the machine it applies to.")

    # the steps: the numbered items in the procedure section (or the whole document when it has none)
    start = next((i for i, x in enumerate(lines) if _PROC.match(x)), None)
    region = lines
    if start is not None:
        end = next((j for j in range(start + 1, len(lines)) if _END.match(lines[j])), len(lines))
        region = lines[start + 1:end]
    items: list[dict] = []
    for raw in region:
        s = raw.strip()
        if not s:
            if items:
                items[-1]["closed"] = True
            continue
        label = None
        if m := _MARK_SUFFIX.search(" " + s):  # Hunar's own PDF label at the end of a step's line (or on its own)
            label, s = ("loto" if "LOCK" in m.group(1) else "isolate"), (" " + s)[:m.start()].strip()
            if not s:
                if items:
                    items[-1]["tag"] = label
                continue
        hit = _step_match(s)
        if hit:
            items.append({"label": hit[0], "text": hit[1], "closed": False, **({"tag": label} if label else {})})
            continue
        if _MD_HEAD.match(s) or _PROC.match(s) or _END.match(s):
            if items:
                items[-1]["closed"] = True
            continue
        last = items[-1] if items else None
        if last and not last["closed"] and (not last["text"].endswith((".", "!", "?", ";", ":")) or s[:1].islower()):
            # a step wrapped onto the next line ("in-" + "charge" stays one word)
            last["text"] += ("" if re.search(r"[A-Za-z]-$", last["text"]) else " ") + s
            if label:
                last["tag"] = label
        elif last:
            last["closed"] = True  # stray text (a footer, a caption) ends the step before it
    if not items:  # no numbered list: a bulleted one
        items = [{"label": str(i), "text": m.group(1), "closed": True}
                 for i, m in enumerate((_BULLET.match(x.strip()) for x in region), start=1) if m]
    labels = [it["label"] for it in items]
    kept = []
    for it in items:
        if any(other.startswith(it["label"] + ".") for other in labels):
            continue  # "4. Procedure" over "4.1 ... 4.2 ...": a group heading, not a step
        words = it["text"].split()
        if len(words) < 2 or (start is None and _SECTION.match(it["text"].strip())):
            continue  # "1. Purpose", "2. Scope"
        kept.append(it)
    if len(kept) > MAX_STEPS:
        notes.append(f"Only the first {MAX_STEPS} steps are kept.")
        kept = kept[:MAX_STEPS]

    steps, explicit = [], False
    for n, it in enumerate(kept, start=1):
        t = " ".join(it["text"].split())
        tag = it.get("tag")
        if m := _MARK_PREFIX.match(t):
            tag, t = m.group(1).lower(), t[m.end():]
        if m := _MARK_SUFFIX.search(t):
            tag, t = ("loto" if "LOCK" in m.group(1) else "isolate"), t[:m.start()]
        explicit = explicit or bool(tag)
        steps.append({"n": n, "text": t.strip()[:600], "isolate": tag == "isolate", "loto": tag == "loto"})
    if explicit:
        marks = "document"
    else:
        suggest_marks(title, steps)
        marks = "suggested" if any(st["isolate"] or st["loto"] for st in steps) else "none"
    if not steps:
        notes.append("No numbered steps were found. Hunar needs the procedure as a numbered list (1. 2. 3.).")
    return {"id": sop_id, "title": title, "applies": applies, "steps": steps, "marks": marks, "notes": notes}


def sop_checks(sop: dict) -> list[str]:
    """What a senior should look at before confirming the lock-out marks, from the marks as they stand."""
    out = []
    first_iso = next((st["n"] for st in sop["steps"] if st["isolate"]), None)
    hands_on = [st["n"] for st in sop["steps"] if not (st["isolate"] or st["loto"]) and HANDS_ON.search(st["text"])
                and (first_iso is None or st["n"] < first_iso)]
    if hands_on and first_iso is None and not LOCKOUT_SUBJECT.search(sop["title"]):
        out.append(f"Step{'s' if len(hands_on) > 1 else ''} {_list(hands_on)} sound{'' if len(hands_on) > 1 else 's'} "
                   "hands-on, but no step isolates the machine. Mark the isolation step and the lock-out steps.")
    elif hands_on and first_iso is not None:
        out.append(f"Step{'s' if len(hands_on) > 1 else ''} {_list(hands_on)} sound{'' if len(hands_on) > 1 else 's'} "
                   f"hands-on but come{'' if len(hands_on) > 1 else 's'} before the isolation step {first_iso}. Fine if "
                   "done on a running machine (as the SOP says); otherwise mark it as needing lock-out.")
    if any(st["loto"] for st in sop["steps"]) and first_iso is None:
        out.append("Some steps need lock-out, but no step says how to isolate the machine. Mark the isolation step.")
    return out


def _list(ns: list[int]) -> str:
    ns = [str(n) for n in ns]
    return ns[0] if len(ns) == 1 else f"{', '.join(ns[:-1])} and {ns[-1]}"


def render_sop(sop: dict) -> str:
    """An SOP in the seed format that store.load_sops reads, so an onboarded SOP behaves exactly like the sample's."""
    lines = [f"# {sop['id']} {_text(sop['title'], 120)}", "", f"Applies to: {sop['applies']}", "", "## Steps"]
    for st in sop["steps"]:
        mark = "[ISOLATE] " if st["isolate"] else "[LOTO] " if st["loto"] else ""
        lines.append(f"{st['n']}. {mark}{' '.join(st['text'].split())}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- the onboarding folder

@dataclass(frozen=True)
class PlantPaths:
    root: Path

    @property
    def record(self) -> Path:
        return self.root / "onboarding.json"

    @property
    def docs(self) -> Path:
        return self.root / "docs"

    @property
    def seed(self) -> Path:
        return self.root / "seed"

    @property
    def state(self) -> Path:
        return self.root / "state"


class Onboarding:
    def __init__(self, root: Path, main_seed: Path):
        self.root = Path(root)
        self.main_seed = Path(main_seed)
        self._lock = threading.RLock()

    # ---- the records
    def paths(self, pid: str) -> PlantPaths:
        if not PLANT_ID.match(pid or ""):
            raise NotFound(pid)
        return PlantPaths(self.root / pid)

    def get(self, pid: str) -> dict:
        p = self.paths(pid).record
        if not p.exists():
            raise NotFound(pid)
        return json.loads(p.read_text("utf-8"))

    def _save(self, rec: dict) -> dict:
        rec["updated_at"] = _now()
        p = self.paths(rec["id"])
        p.root.mkdir(parents=True, exist_ok=True)
        tmp = p.record.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(p.record)
        return rec

    def all(self) -> list[dict]:
        out = []
        if self.root.exists():
            for p in sorted(self.root.glob("*/onboarding.json")):
                try:
                    out.append(json.loads(p.read_text("utf-8")))
                except (OSError, ValueError):
                    continue
        return sorted(out, key=lambda r: -r.get("updated_at", 0))

    def live(self) -> list[dict]:
        return [r for r in self.all() if r.get("status") == "live"]

    def create(self, name: str) -> dict:
        name = _text(name, 80)
        if len(name) < 2:
            raise Invalid("Give the plant a name, for example “Shree Cement, Beawar Line 3”.")
        with self._lock:
            if len(self.all()) >= MAX_PLANTS:
                raise Invalid(f"This server holds at most {MAX_PLANTS} plants. Remove a draft first.")
            base = slug(name)
            pid, n = base, 2
            while self.paths(pid).root.exists():
                pid, n = f"{base[:36]}-{n}", n + 1
            now = _now()
            rec = {"id": pid, "status": "draft", "created_at": now, "updated_at": now, "live_at": None, "published_at": None,
                   "profile": {"plant": name, "site": "", "industry": "", "languages": ["Hinglish", "English"],
                               "key": suggest_key(name), "isolation": dict(gates.DEFAULT_ISOLATION)},
                   "people": [], "assets": [], "docs": [], "jira": {"mode": ""}}
            return self._save(rec)

    def delete(self, pid: str) -> None:
        with self._lock:
            rec = self.get(pid)
            if rec["status"] == "live":
                raise Invalid("A live plant can't be removed from here. Its technicians may be using it.")
            shutil.rmtree(self.paths(pid).root)

    # ---- the steps
    def set_profile(self, pid: str, data: dict) -> dict:
        with self._lock:
            rec = self.get(pid)
            locked = rec["jira"].get("key") if rec["jira"].get("mode") in ("created", "existing") else None
            rec["profile"] = clean_profile(data or {}, jira_key_locked=locked)
            return self._save(rec)

    def set_people(self, pid: str, rows: list) -> dict:
        with self._lock:
            rec = self.get(pid)
            rec["people"] = clean_people(rows, rec["people"])
            names = {p["id"]: p for p in rec["people"]}
            for d in rec["docs"]:  # a check by someone no longer listed as a senior no longer counts
                if d.get("reviewed_by_id") and (names.get(d["reviewed_by_id"]) or {}).get("role") != "senior":
                    d.update(reviewed_by="", reviewed_by_id="", reviewed_at=None)
            return self._save(rec)

    def set_assets(self, pid: str, rows: list) -> dict:
        with self._lock:
            rec = self.get(pid)
            rec["assets"] = clean_assets(rows)
            return self._save(rec)

    def set_jira(self, pid: str, jira: dict) -> dict:
        with self._lock:
            rec = self.get(pid)
            rec["jira"] = jira
            if jira.get("key"):
                rec["profile"]["key"] = jira["key"]
            return self._save(rec)

    # ---- documents
    def add_doc(self, pid: str, filename: str, kind: str, data: bytes) -> dict:
        name = PurePath(_text(filename, 120) or "document").name
        ext = PurePath(name).suffix.lower()
        if kind not in ("sop", "manual"):
            raise Invalid("Say whether this is an SOP or a maker's manual.")
        if kind == "manual" and ext != ".pdf":
            raise Invalid("Upload makers' manuals as PDF.")
        if ext not in DOC_TYPES:
            raise Invalid("Upload SOPs as PDF, Word (.docx), Markdown or text files.")
        if not data:
            raise Invalid(f"{name} is empty.")
        if len(data) > MAX_DOC_BYTES:
            raise Invalid(f"{name} is over {MAX_DOC_BYTES // 1_000_000} MB.")
        sha = hashlib.sha256(data).hexdigest()
        with self._lock:
            rec = self.get(pid)
            if len(rec["docs"]) >= MAX_DOCS:
                raise Invalid(f"At most {MAX_DOCS} documents for now.")
            dup = next((d for d in rec["docs"] if d["sha256"] == sha), None)
            if dup:
                raise Invalid(f"{name} is already uploaded, as {dup['name']}.")
            text, pages = extract_text(name, data)
            doc = {"id": f"D-{secrets.token_hex(3)}", "kind": kind, "name": name, "bytes": len(data), "sha256": sha,
                   "pages": pages, "uploaded_at": _now(), "reviewed_by": "", "reviewed_by_id": "", "reviewed_at": None}
            if kind == "sop":
                if len(text.strip()) < 40:
                    raise Invalid(f"No text could be read from {name}. If it is a scan, upload the original Word file or "
                                  "a PDF exported from it.")
                assets = {a["tag"]: a for a in rec["assets"]}
                doc["sop"] = parse_sop(text, name, assets, taken={d["sop"]["id"] for d in rec["docs"] if d.get("sop")})
            p = self.paths(pid)
            p.docs.mkdir(parents=True, exist_ok=True)
            doc["file"] = f"{doc['id']}{ext}"
            (p.docs / doc["file"]).write_bytes(data)
            rec["docs"].append(doc)
            self._save(rec)
            return doc

    def update_doc(self, pid: str, did: str, change: dict) -> dict:
        """Change an SOP's title, machine or lock-out marks, or record a senior's check of its marks."""
        with self._lock:
            rec = self.get(pid)
            doc = next((d for d in rec["docs"] if d["id"] == did), None)
            if doc is None:
                raise NotFound(did)
            sop = doc.get("sop")
            if sop is None:
                raise Invalid("Only SOPs have steps and lock-out marks.")
            touched = False
            if "title" in change:
                t = _text(change["title"], 120)
                if len(t) < 2:
                    raise Invalid("Give the SOP a title.")
                sop["title"] = t
            if "applies" in change:
                a = change["applies"]
                if a != "all" and a not in {x["tag"] for x in rec["assets"]}:
                    raise Invalid("Pick a machine from the equipment list, or All equipment.")
                touched = touched or a != sop["applies"]
                sop["applies"] = a
            if "marks" in change:
                marks = {int(m["n"]): m.get("mark", "none") for m in change["marks"] or []}
                if any(v not in ("none", "isolate", "loto") for v in marks.values()):
                    raise Invalid("A step is none, isolate or loto.")
                for st in sop["steps"]:
                    if st["n"] in marks:
                        new = (marks[st["n"]] == "isolate", marks[st["n"]] == "loto")
                        touched = touched or new != (st["isolate"], st["loto"])
                        st["isolate"], st["loto"] = new
            if touched:
                doc.update(reviewed_by="", reviewed_by_id="", reviewed_at=None)
                if sop["marks"] != "checked":
                    sop["marks"] = "edited"
            if change.get("review"):
                person = next((p for p in rec["people"] if p["id"] == change["review"]), None)
                if not person or person["role"] != "senior":
                    raise Invalid("Only a senior technician listed for this plant can check the lock-out marks.")
                if not sop["steps"]:
                    raise Invalid("This SOP has no steps to check. Upload a version with a numbered list.")
                doc.update(reviewed_by=f"{person['name']}{person.get('honorific', '')}", reviewed_by_id=person["id"],
                           reviewed_at=_now())
            elif change.get("review") is False:
                doc.update(reviewed_by="", reviewed_by_id="", reviewed_at=None)
            self._save(rec)
            return doc

    def delete_doc(self, pid: str, did: str) -> None:
        with self._lock:
            rec = self.get(pid)
            doc = next((d for d in rec["docs"] if d["id"] == did), None)
            if doc is None:
                raise NotFound(did)
            rec["docs"].remove(doc)
            (self.paths(pid).docs / doc["file"]).unlink(missing_ok=True)
            self._save(rec)

    # ---- readiness and go-live
    def readiness(self, rec: dict) -> list[dict]:
        """Every check before go-live: {id, step, ok, required, label, detail}."""
        prof, people, assets = rec["profile"], rec["people"], rec["assets"]
        tags = {a["tag"] for a in assets}
        sops = [d for d in rec["docs"] if d.get("sop")]
        missing = people_problems(people)
        bad_applies = [d["sop"]["id"] for d in sops if d["sop"]["applies"] != "all" and d["sop"]["applies"] not in tags]
        empty = [d["sop"]["id"] for d in sops if not d["sop"]["steps"]]
        unchecked = [d["sop"]["id"] for d in sops if d["sop"]["steps"] and not d.get("reviewed_by")]
        covered = {d["sop"]["applies"] for d in sops if any(st["isolate"] for st in d["sop"]["steps"])}
        bare = [a["tag"] for a in assets if a["criticality"] == "A" and a["tag"] not in covered]
        lockout = any(LOCKOUT_SUBJECT.search(d["sop"]["title"]) for d in sops)
        jira = rec["jira"].get("mode")
        checks = [
            ("profile", "plant", True, "Plant details", bool(prof.get("plant") and prof.get("key")),
             f"{prof.get('plant')} · work orders {prof.get('key')}-… · isolation shown by {isolation_summary(prof)}"
             if prof.get("plant") else "Name the plant."),
            ("people", "people", True, "Who's who", not missing,
             f"{len(people)} people" if not missing else "Add " + "; ".join(missing) + "."),
            ("equipment", "equipment", True, "Equipment list", bool(assets),
             f"{len(assets)} machine{'s' * (len(assets) != 1)}" if assets else "Add at least one machine."),
            ("sops", "documents", True, "SOPs read", bool(sops) and not empty and not bad_applies,
             "Upload at least one SOP." if not sops else
             f"No steps found in {', '.join(empty)}." if empty else
             f"{', '.join(bad_applies)} applies to a machine that isn't in the equipment list." if bad_applies else
             f"{len(sops)} SOP{'s' * (len(sops) != 1)}, {sum(len(d['sop']['steps']) for d in sops)} steps"),
            ("marks", "documents", True, "Lock-out marks checked by a senior", bool(sops) and not unchecked,
             "Upload the SOPs first." if not sops else f"Waiting for a senior on {', '.join(unchecked[:6])}"
             f"{'…' if len(unchecked) > 6 else ''}." if unchecked else "Every SOP checked"),
            ("jira", "jira", True, "Jira project", jira in ("created", "existing", "skipped"),
             {"created": f"{rec['jira'].get('key')} created", "existing": f"Connected to {rec['jira'].get('key')}",
              "skipped": "Skipped: work orders stay in Hunar"}.get(jira, "Create the project, or skip it for now.")),
            ("coverage", "documents", False, "Isolation steps for A-critical machines", not bare,
             f"No SOP isolates {', '.join(bare[:6])}{'…' if len(bare) > 6 else ''}. Hunar will tell technicians to escalate."
             if bare else "Every A-critical machine has one"),
            ("lockout", "documents", False, "The plant's lock-out procedure", lockout,
             "Included" if lockout else "Recommended: upload the general lock-out tag-out SOP, so Hunar can explain it."),
        ]
        return [{"id": i, "step": st, "required": req, "label": label, "ok": ok, "detail": detail}
                for i, st, req, label, ok, detail in checks]

    def steps_done(self, rec: dict) -> dict:
        c = {x["id"]: x["ok"] for x in self.readiness(rec)}
        return {"plant": c["profile"], "people": c["people"], "equipment": c["equipment"],
                "documents": c["sops"] and c["marks"], "jira": c["jira"], "live": rec["status"] == "live"}

    def view(self, rec: dict) -> dict:
        checks = self.readiness(rec)
        docs = []
        for d in rec["docs"]:
            d = dict(d)
            if d.get("sop"):
                d["checks"] = sop_checks(d["sop"])
            docs.append(d)
        out = {**rec, "docs": docs, "readiness": checks, "ready": all(c["ok"] for c in checks if c["required"]),
               "done": self.steps_done(rec)}
        if rec["status"] == "live":
            base = f"/p/{rec['id']}/app"
            out["links"] = {"app": base, "floor": f"{base}#floor", "approvals": f"{base}#senior", "ops": f"{base}#ops"}
        return out

    def summary(self, rec: dict) -> dict:
        done = self.steps_done(rec)
        return {"id": rec["id"], "plant": rec["profile"]["plant"], "site": rec["profile"].get("site", ""),
                "status": rec["status"], "updated_at": rec["updated_at"], "live_at": rec.get("live_at"),
                "steps_done": sum(done.values()), "steps": len(done), "jira": rec["jira"].get("key"),
                "app": f"/p/{rec['id']}/app" if rec["status"] == "live" else None}

    def go_live(self, pid: str) -> dict:
        """Check everything, write the plant's seed folder, and mark it live. Safe to repeat: it publishes changes."""
        with self._lock:
            rec = self.get(pid)
            failing = [c for c in self.readiness(rec) if c["required"] and not c["ok"]]
            if failing:
                raise Invalid("Not ready to go live yet.", [f"{c['label']}: {c['detail']}" for c in failing])
            self._write_seed(rec)
            now = _now()
            rec["status"] = "live"
            rec["live_at"] = rec.get("live_at") or now
            rec["published_at"] = now
            return self._save(rec)

    def _write_seed(self, rec: dict) -> None:
        p = self.paths(rec["id"])
        tmp = p.root / "seed.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        (tmp / "sops").mkdir(parents=True)
        prof, people = rec["profile"], rec["people"]

        def first(*role_names):
            return next((x for r in role_names for x in people if x["role"] == r), None)

        senior, supervisor = first("senior"), first("supervisor")
        tech = first("technician", "trainee", "senior")
        plant = {
            "_note": f"Onboarded through Hunar's /onboard on {time.strftime('%Y-%m-%d', time.gmtime())}.",
            "plant": prof["plant"],
            "site": prof.get("site", ""),
            "industry": prof.get("industry", ""),
            "senior": {"name": senior["name"], "honorific": senior.get("honorific", ""), "role": "Senior maintenance technician"},
            "technician": {"name": tech["name"], "languages": prof["languages"]},
            "work_order_prefix": prof["key"],
            "supervisor": {"name": supervisor["name"], "role": "Shift supervisor"},
            # how a technician shows a machine is isolated: lock, permit or key number, and whether they try-start it
            "isolation": gates.isolation_of(prof),
        }
        files = {
            "plant.json": plant,
            # floor roles first, as in the sample plant: the Floor's "Speaking as" starts on a technician
            "people.json": [{"id": x["id"], "name": f"{x['name']}{x.get('honorific', '')}", "role": x["role"]}
                            for x in sorted(people, key=lambda x: ("technician", "trainee", "senior", "supervisor").index(x["role"]))],
            "assets.json": rec["assets"],
            "spares.json": [],
            "history.json": [],
            "know_how.json": [],
        }
        for name, data in files.items():
            (tmp / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
        library = self.main_seed / "manuals.json"  # the makers' manuals library is shared: it matches by equipment type
        if library.exists():
            shutil.copy(library, tmp / "manuals.json")
        for d in rec["docs"]:
            if d.get("sop"):
                (tmp / "sops" / f"{d['sop']['id']}.md").write_text(render_sop(d["sop"]), "utf-8")
        shutil.rmtree(p.seed, ignore_errors=True)
        tmp.replace(p.seed)
        p.state.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- the plant's Jira project

KANBAN = "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic"  # company-managed Kanban, as the sample's MNT is


def jira_check(client, key: str, reserved: str | None = None) -> dict:
    """Can this plant have a Jira project with this key? Read-only."""
    key = (key or "").strip().upper()
    out = {"key": key, "ok": False, "exists": False}
    if not JIRA_KEY.match(key):
        return {**out, "message": "2 to 10 capital letters or digits, starting with a letter, like SCB or LINE3."}
    if reserved and key == reserved.upper():
        return {**out, "message": f"{key} is the sample plant's project. Pick another key."}
    info = client.project_info(key)
    if info:
        return {**out, "exists": True, "name": info.get("name", ""), "url": client.browse_url_project(key),
                "message": f"{key} is already a project on this Jira site: “{info.get('name', '')}”."}
    problem = client.validate_key(key)
    if problem:
        return {**out, "message": problem}
    return {**out, "ok": True, "message": f"{key} is free."}


def jira_create(client, key: str, name: str, plant: str, reserved: str | None = None) -> dict:
    check = jira_check(client, key, reserved)
    if not check["ok"]:
        raise Invalid(check["message"])
    name = _text(name, 80) or f"{plant} maintenance"[:80]
    me = client.myself()
    desc = (f"Work orders for {plant}, raised by voice through Hunar. An issue is created only after Hunar reads the "
            "order back and the technician says yes, and after the shift supervisor's approval when the order needs it.")
    res = client.create_project(key, name, me.get("accountId"), desc, template=KANBAN)
    types = client.issue_types(key)
    return {"mode": "created", "key": key, "name": name, "id": str(res.get("id", "")), "url": client.browse_url_project(key),
            "lead": me.get("displayName", ""), "issue_types": types, "has_task": "Task" in types, "at": _now()}


def jira_connect(client, key: str, reserved: str | None = None) -> dict:
    key = (key or "").strip().upper()
    if not JIRA_KEY.match(key):
        raise Invalid("2 to 10 capital letters or digits, starting with a letter, like SCB or LINE3.")
    if reserved and key == reserved.upper():
        raise Invalid(f"{key} is the sample plant's project. Pick another key.")
    info = client.project_info(key)
    if not info:
        raise Invalid(f"There is no project {key} on this Jira site that Hunar can see.")
    types = client.issue_types(key)
    if "Task" not in types:
        raise Invalid(f"{key} has no Task issue type, and Hunar raises each work order as a Task.")
    return {"mode": "existing", "key": key, "name": info.get("name", ""), "id": str(info.get("id", "")),
            "url": client.browse_url_project(key), "issue_types": types, "has_task": True, "at": _now()}
