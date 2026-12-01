"""Fill the Build with Gemini idea template for Hunar (python-pptx, template kept intact)."""

import copy
import sys
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
SHOTS = Path(sys.argv[3])
WORK = Path(__file__).parent

INK = RGBColor(0x0F, 0x10, 0x16)
MUTED = RGBColor(0x5F, 0x63, 0x68)
CARD = RGBColor(0xF1, 0xF3, 0xF4)
LINE = RGBColor(0xDA, 0xDC, 0xE0)
BLUE = RGBColor(0x1A, 0x73, 0xE8)
BLUE_SOFT = RGBColor(0xE8, 0xF0, 0xFE)
ORANGE = RGBColor(0xE3, 0x74, 0x00)
ORANGE_SOFT = RGBColor(0xFE, 0xF1, 0xE3)
GREEN = RGBColor(0x18, 0x80, 0x38)
GREEN_SOFT = RGBColor(0xE6, 0xF4, 0xEA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Google Sans"

prs = Presentation(SRC)
S = prs.slides


# ---------------- helpers ----------------
def title_box(slide):
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            return sh
    raise RuntimeError("no title box")


def set_title(slide, text):
    """Keep the template's own title styling; drop guidance paragraphs."""
    sh = title_box(slide)
    tf = sh.text_frame
    paras = tf.paragraphs
    first = paras[0]
    runs = [r for r in first.runs if r.text.strip()]
    keep = runs[0]
    for r in first.runs:
        if r._r is not keep._r:
            r._r.getparent().remove(r._r)
    keep.text = text
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    sh.height = Inches(0.5)
    return sh


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margin=0.0, name=None):
    """paras: list of dicts {t | runs, size, bold, color, align, space_after, bullet}."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = p.get("align", PP_ALIGN.LEFT)
        if p.get("space_after") is not None:
            para.space_after = Pt(p["space_after"])
        if p.get("space_before") is not None:
            para.space_before = Pt(p["space_before"])
        if p.get("line") is not None:
            para.line_spacing = p["line"]
        runs = p.get("runs") or [{"t": p["t"]}]
        for rd in runs:
            r = para.add_run()
            r.text = rd["t"]
            f = r.font
            f.name = FONT
            f.size = Pt(rd.get("size", p.get("size", 12)))
            f.bold = rd.get("bold", p.get("bold", False))
            f.italic = rd.get("italic", p.get("italic", False))
            f.color.rgb = rd.get("color", p.get("color", INK))
        if p.get("bullet"):
            pPr = para._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.17)))
            pPr.set("indent", str(-Inches(0.15)))
            for tag in ("a:buNone", "a:buChar", "a:buAutoNum"):
                for el in pPr.findall(qn(tag)):
                    pPr.remove(el)
            buClr = etree.SubElement(pPr, qn("a:buClr"))
            etree.SubElement(buClr, qn("a:srgbClr")).set("val", str(p.get("bullet_color", BLUE)))
            etree.SubElement(pPr, qn("a:buSzPct")).set("val", "100000")
            bu = etree.SubElement(pPr, qn("a:buChar"))
            bu.set("char", "•")
    return tb


def box(slide, x, y, w, h, fill=CARD, line=None, dash=False, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None):
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        sh.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = min(0.5, radius / min(w, h))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(1.25)
        if dash:
            sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def circle(slide, x, y, d, label, fill=BLUE, color=WHITE, size=12):
    c = box(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    tf = c.text_frame
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", 0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), True, color
    return c


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.5, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def pill(slide, x, y, w, label, fill, color, size=9, h=0.24):
    p = box(slide, x, y, w, h, fill=fill, radius=h / 2)
    tf = p.text_frame
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", 0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    r = para.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), True, color
    return p


def shot(name, out_name, crop_h=900, width=1400):
    im = Image.open(SHOTS / name).convert("RGB")
    im = im.crop((0, 0, im.width, min(im.height, crop_h)))
    im.thumbnail((width, width))
    path = WORK / out_name
    im.save(path, "JPEG", quality=86, optimize=True)
    return path


def framed_image(slide, path, x, y, w):
    im = Image.open(path)
    h = w * im.height / im.width
    frame = box(slide, x - 0.03, y - 0.03, w + 0.06, h + 0.06, fill=WHITE, line=LINE, radius=0.06)
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    return pic, h


# =============== Slide 1: team ===============
s = S[0]
values = {"Team Name :": "  Hunar", "Team Leader Name :": "  Praveen Saharan",
          "Problem Statement :": "  PS 01 · Voice-Powered Enterprise Knowledge & Decision Agent"}
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.strip() in values:
        key = sh.text_frame.text.strip()
        p = sh.text_frame.paragraphs[0]
        src = p.runs[0]._r
        new = copy.deepcopy(src)
        p._p.insert(list(p._p).index(src) + 1, new)
        from pptx.text.text import _Run

        run = _Run(new, p)
        run.text = values[key]
        rPr = new.find(qn("a:rPr"))
        for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
            el = rPr.find(qn(tag))
            if el is not None:
                el.set("typeface", "Google Sans")
        if "PS 01" in run.text:
            rPr.set("sz", "1400")

# =============== Slide 2: brief ===============
s = S[1]
set_title(s, "Brief about the Idea:")
box(s, 0.45, 1.55, 5.35, 3.4, fill=CARD, name="Scene card")
text(s, 0.7, 1.72, 4.9, 3.45, [
    {"t": "ONE NIGHT SHIFT", "size": 9, "bold": True, "color": ORANGE, "space_after": 6},
    {"runs": [{"t": "Pump P-101 starts shaking right after a restart. Arjun has grease on his hands and the pump house roaring around him. He asks out loud: "},
              {"t": "“P-101 restart ke baad achanak vibration aa gaya, pehle kya check karun?”", "italic": True}],
     "size": 11.5, "space_after": 8, "line": 1.08},
    {"t": "Hunar answers in Hinglish. The manual says to check alignment, and Ramesh-ji, 22 years on this line, has an approved tip: a jump right after a restart means the coupling, not the bearing. Then Arjun hears Ramesh-ji say it in his own voice.",
     "size": 11.5, "space_after": 8, "line": 1.08},
    {"runs": [{"t": "Before any repair step, Hunar asks for his lock number and won’t go further until he says it. He says "},
              {"t": "“haan, bana do”", "italic": True},
              {"t": " and the work order is raised. What he found goes to Ramesh-ji to approve for the next shift."}],
     "size": 11.5, "line": 1.08},
], name="Scene text")
text(s, 6.15, 1.55, 3.4, 1.15, [
    {"t": "Hunar", "size": 22, "bold": True, "color": INK, "space_after": 2},
    {"t": "The voice of your best technician, on every shift.", "size": 12.5, "color": MUTED},
], name="Pitch")
rows = [
    ("1", "Ask by voice", "Hindi, Tamil, Hinglish, Tanglish. Hands busy, plant noise, interrupt any time."),
    ("2", "Grounded answer", "SOPs, seniors’ approved tips and past work orders, cited, in the senior’s own voice."),
    ("3", "Safe action", "Lock-out before any step, danger words stop the job, work order after a spoken read-back."),
]
y = 2.85
for n, head, body in rows:
    circle(s, 6.15, y + 0.02, 0.36, n, fill=BLUE if n != "3" else ORANGE)
    text(s, 6.65, y - 0.04, 2.9, 0.78, [
        {"t": head, "size": 12, "bold": True, "space_after": 1},
        {"t": body, "size": 10, "color": MUTED, "line": 1.05},
    ])
    y += 0.8

# =============== Slide 3: opportunity ===============
s = S[2]
set_title(s, "Opportunity:")
cards = [
    ("How is it different from existing ideas?", BLUE, [
        "Most voice assistants answer only from documents. Hunar also carries what is not written: seniors’ approved tips, played in their own voice.",
        "Safety and actions are enforced in code, not left to the model.",
        "What workers discover flows back as new knowledge, after a senior approves it.",
    ]),
    ("How will it solve the problem?", GREEN, [
        "Hands-free questions in the language the technician speaks.",
        "Answers from English SOPs, approved tips and past work orders, with sources on screen.",
        "Spares checked and the work order raised by voice, so no walk to a terminal.",
    ]),
    ("USP of the proposed solution", ORANGE, [
        "The senior’s original recording is the citation, never a cloned voice.",
        "No step on a running machine until the technician says their lock number.",
        "Code, not the model, enforces safety: lock-out, danger words, role limits, read-back.",
    ]),
]
x = 0.45
for head, col, bullets in cards:
    box(s, x, 1.55, 2.92, 3.45, fill=CARD)
    circle(s, x + 0.22, 1.75, 0.34, str(cards.index((head, col, bullets)) + 1), fill=col, size=12)
    text(s, x + 0.22, 2.2, 2.5, 0.62, [{"t": head, "size": 12.5, "bold": True, "line": 1.0}])
    text(s, x + 0.22, 2.85, 2.52, 2.35, [
        {"t": b, "size": 10.5, "color": INK, "bullet": True, "bullet_color": col, "space_after": 6, "line": 1.05} for b in bullets
    ])
    x += 3.1

# =============== Slide 4: features ===============
s = S[3]
set_title(s, "List of features offered by the solution")
feats = [
    ("Speaks your language", "Hindi, Tamil, Hinglish, Tanglish. Turn-taking, interruptions, plant noise.", BLUE),
    ("Three cited sources", "SOP PDFs via Agent Search, seniors’ approved tips and past work orders, in one lookup.", BLUE),
    ("The senior’s own voice", "Each approved tip plays the senior’s original recording as the citation.", BLUE),
    ("Knowledge capture", "What technicians find is saved in their words; used only after a senior approves.", GREEN),
    ("Lock-out in code", "Steps on a live machine stay hidden until the technician says their lock number.", ORANGE),
    ("Danger words stop the job", "“Burning”, “spark”, “dhuan” trigger a stop order and alert the senior at once.", ORANGE),
    ("Work orders by voice", "Read-back + yes, then raised in Jira. Duplicates, corrections and cancel handled.", ORANGE),
    ("Role permissions", "Trainee, technician, senior, supervisor limits in code; critical work needs approval.", GREEN),
]
cw, gap = 2.14, 0.18
for i, (head, body, col) in enumerate(feats):
    cx = 0.45 + (i % 4) * (cw + gap)
    cy = 1.55 + (i // 4) * 1.62
    box(s, cx, cy, cw, 1.47, fill=CARD)
    circle(s, cx + 0.16, cy + 0.17, 0.32, str(i + 1), fill=col, size=11)
    text(s, cx + 0.56, cy + 0.12, cw - 0.64, 0.45, [{"t": head, "size": 10.5, "bold": True, "line": 0.95}], anchor=MSO_ANCHOR.MIDDLE)
    text(s, cx + 0.16, cy + 0.62, cw - 0.3, 0.82, [{"t": body, "size": 9.5, "color": MUTED, "line": 1.03}])
text(s, 0.45, 4.72, 9.1, 0.26, [{"runs": [
    {"t": "Inputs it accepts: ", "bold": True, "color": INK},
    {"t": "voice (live or recorded) · photos (camera) · SOP PDFs (in Cloud Storage, indexed by Agent Search).", "color": MUTED},
], "size": 10.5}], anchor=MSO_ANCHOR.MIDDLE, name="Inputs")
text(s, 0.45, 5.0, 9.1, 0.26, [{"runs": [
    {"t": "Ops dashboard: ", "bold": True, "color": INK},
    {"t": "time to first word and to a cited answer, exceptions caught, unsafe actions blocked, approvals, cost per answer.", "color": MUTED},
], "size": 10.5}], anchor=MSO_ANCHOR.MIDDLE)

# =============== Slide 5: process flow ===============
s = S[4]
set_title(s, "Process flow diagram")
steps = [
    ("Speak", "“P-101 mein vibration…” or a photo. Gemini Live hears Hinglish", "Danger words stop the job and alert the senior"),
    ("Identify", "lookup_asset finds the machine", "Tag must be in the asset register"),
    ("Retrieve", "One call: Agent Search over SOPs, approved tips, past work orders", "Only approved tips are searchable"),
    ("Answer", "Reply in Hinglish, sources on screen, senior’s clip plays", "Cited ids must come from a search"),
    ("Safe steps", "get_steps walks the procedure", "Withheld until the lock number is spoken"),
    ("Act", "Spares, Jira work order, supervisor if critical", "Read-back + “haan”; duplicates caught"),
]
w, gap, x0, y0 = 1.33, 0.22, 0.45, 1.6
for i, (head, body, gate) in enumerate(steps):
    x = x0 + i * (w + gap)
    box(s, x, y0, w, 1.55, fill=BLUE_SOFT if i else BLUE)
    circle(s, x + 0.12, y0 + 0.12, 0.3, str(i + 1), fill=WHITE if i == 0 else BLUE, color=BLUE if i == 0 else WHITE, size=10)
    text(s, x + 0.12, y0 + 0.46, w - 0.2, 0.3, [{"t": head, "size": 11.5, "bold": True, "color": WHITE if i == 0 else INK}])
    text(s, x + 0.12, y0 + 0.78, w - 0.2, 0.75, [{"t": body, "size": 9, "color": WHITE if i == 0 else MUTED, "line": 1.02}])
    box(s, x, y0 + 1.7, w, 0.72, fill=ORANGE_SOFT)
    text(s, x + 0.08, y0 + 1.72, w - 0.14, 0.68, [
        {"t": "CODE GATE" if i else "ALWAYS ON", "size": 7.5, "bold": True, "color": ORANGE, "space_after": 1},
        {"t": gate, "size": 8.5, "color": INK, "line": 1.0},
    ])
    if i < len(steps) - 1:
        arrow(s, x + w + 0.02, y0 + 0.78, x + w + gap - 0.02, y0 + 0.78, color=BLUE)
# learning loop
ly = 4.45
box(s, 0.45, ly, 9.1, 0.8, fill=GREEN_SOFT)
loop = ["After the job, the technician says what they found", "capture_learning saves it with their clip (quote checked)", "The senior approves it in Gemini Enterprise", "Every shift can now use it"]
lw = 2.0
for i, t_ in enumerate(loop):
    lx = 0.65 + i * 2.25
    text(s, lx, ly + 0.08, lw, 0.64, [{"t": t_, "size": 9.5, "color": INK, "line": 1.02}], anchor=MSO_ANCHOR.MIDDLE)
    if i < len(loop) - 1:
        arrow(s, lx + lw + 0.02, ly + 0.4, lx + 2.23, ly + 0.4, color=GREEN)
text(s, 0.45, 4.18, 4.0, 0.25, [{"t": "LEARNING LOOP (PS01 BONUS)", "size": 8.5, "bold": True, "color": GREEN}])

# =============== Slide 6: wireframes ===============
s = S[5]
set_title(s, "Wireframes / screens of the working prototype")
SHOTS = Path(sys.argv[4]) if len(sys.argv) > 4 else SHOTS
floor = shot("3_floor_end.png", "s6_floor.jpg")
senior = shot("4_senior.png", "s6_senior.jpg", crop_h=640)
ops = shot("5_ops.png", "s6_ops.jpg", crop_h=640)
_, h1 = framed_image(s, floor, 0.48, 1.6, 5.55)
_, h2 = framed_image(s, senior, 6.27, 1.6, 3.25)
_, h3 = framed_image(s, ops, 6.27, 1.6 + h2 + 0.36, 3.25)
text(s, 0.48, 1.6 + h1 + 0.07, 5.55, 0.25, [{"runs": [
    {"t": "Floor (technician): ", "bold": True}, {"t": "danger stop, lock-out status, duplicate caught, learning, work order", "color": MUTED}], "size": 9}])
text(s, 6.27, 1.6 + h2 + 0.06, 3.25, 0.25, [{"runs": [{"t": "Approvals: ", "bold": True}, {"t": "alerts, supervisor orders, senior tips", "color": MUTED}], "size": 9}])
text(s, 6.27, 1.6 + h2 + 0.36 + h3 + 0.06, 3.25, 0.25, [{"runs": [{"t": "Ops: ", "bold": True}, {"t": "latency, work orders, cost per answer", "color": MUTED}], "size": 9}])

# =============== Slide 7: architecture ===============
s = S[6]
set_title(s, "Architecture diagram of the proposed solution")


def node(x, y, w, h, head, sub, fill=CARD, line=None, dash=False, head_color=INK, size=10.5, sub_color=MUTED):
    box(s, x, y, w, h, fill=fill, line=line, dash=dash)
    text(s, x + 0.12, y + 0.06, w - 0.22, h - 0.1, [
        {"t": head, "size": size, "bold": True, "color": head_color, "space_after": 1},
        {"t": sub, "size": 8.5, "color": sub_color, "line": 1.0},
    ], anchor=MSO_ANCHOR.MIDDLE)


node(0.45, 1.65, 1.85, 0.95, "Technician", "Phone or headset: voice and photos, Hindi / Tamil / Hinglish")
node(0.45, 3.95, 1.85, 0.95, "Senior + supervisor", "Approve tips, critical work orders and alerts on cards in Gemini Enterprise")
node(2.75, 1.6, 3.05, 1.0, "Hunar app + bridge", "Web app (Floor, Approvals, Ops) + FastAPI WebSocket bridge on Cloud Run; 16 kHz in, 24 kHz out", fill=BLUE_SOFT)
node(2.75, 2.8, 3.05, 0.95, "Code gates (14 tools)", "Asset tag · citation · lock-out · read-back + yes · roles · duplicates · danger words", fill=ORANGE_SOFT)
node(2.75, 3.95, 3.05, 0.95, "Gemini Enterprise app", "Hunar Approvals: A2A agent + A2UI approval cards (built) · registration needs the app", fill=WHITE, line=BLUE, dash=True)
node(6.25, 1.6, 3.3, 1.0, "Gemini 3.8 Live (native audio)", "Gemini Enterprise Agent Platform, asia-south1 Mumbai · barge-in, transcription, function calling", fill=BLUE, head_color=WHITE, sub_color=BLUE_SOFT)
srcs = [
    ("Agent Search over the SOP PDFs", "Cloud Storage bucket · layout parser · 100-token chunks", False),
    ("Asset register + spares", "Tags, state, stock and store location", False),
    ("Know-how store", "Approved tips + senior’s recordings", False),
    ("Work orders", "Past orders as knowledge; new ones raised in Jira Cloud", False),
]
sy = 2.8
for head, sub, planned in srcs:
    node(6.25, sy, 3.3, 0.5, head, sub, fill=WHITE if planned else CARD, line=BLUE if planned else None, dash=planned, size=9.5)
    sy += 0.56
# the Live box text is white; fix its sub colour
arrow(s, 2.32, 2.12, 2.73, 2.12, color=BLUE)
arrow(s, 5.82, 2.1, 6.23, 2.1, color=BLUE)
arrow(s, 4.27, 2.62, 4.27, 2.78, color=ORANGE)
arrow(s, 5.82, 3.27, 6.23, 3.27, color=ORANGE)
arrow(s, 2.32, 4.42, 2.73, 4.42, color=BLUE)
arrow(s, 5.82, 4.42, 6.23, 4.1, color=GREEN, dash=True)
text(s, 0.45, 5.0, 9.1, 0.3, [{"runs": [
    {"t": "Filled boxes: ", "bold": True}, {"t": "working prototype.   ", "color": MUTED},
    {"t": "Dashed blue: ", "bold": True, "color": BLUE}, {"t": "built, registration pending; next: an ADK agent on Agent Runtime with Memory Bank, and Model Armor.", "color": MUTED}],
    "size": 8.5}])

# =============== Slide 8: technologies ===============
s = S[7]
set_title(s, "Technologies to be used in the solution:")
tech = [
    ("Voice & AI", BLUE, ["Gemini 3.8 Live: native audio-to-audio, barge-in, live transcription, session resumption, function calling",
                         "Gemini 3.8 Flash: reads uploaded PDFs, docs and photos*", "Gemini TTS: synthetic test voices only"]),
    ("Gemini Enterprise & Google Cloud", BLUE, ["Gemini Enterprise Agent Platform (Vertex AI), asia-south1",
                                               "Agent Search over the SOP PDFs in Cloud Storage", "Gemini Enterprise app: A2A agent with A2UI approval cards",
                                               "ADK agent on Agent Runtime, Memory Bank*, Model Armor*", "Cloud Run, Cloud Storage"]),
    ("Backend", ORANGE, ["Python 3.12, FastAPI WebSocket bridge, google-genai SDK", "14 tools behind deterministic code gates and role limits",
                         "JSON store for assets, tips and work orders", "Jira Cloud work orders over its REST API",
                         "Uploads: PDFs, Word docs, photos and voice files to Cloud Storage*"]),
    ("App & quality", GREEN, ["Web app for phone and tablet: technician, senior, ops", "AudioWorklet 16 kHz mic, 24 kHz playback",
                              "pytest, live end-to-end runs, headless Chromium with plant noise"]),
]
for i, (head, col, items) in enumerate(tech):
    cx = 0.45 + (i % 2) * 4.62
    cy = 1.55 + (i // 2) * 1.86
    box(s, cx, cy, 4.48, 1.72, fill=CARD)
    circle(s, cx + 0.18, cy + 0.17, 0.3, "●", fill=col, size=8)
    text(s, cx + 0.6, cy + 0.12, 3.7, 0.38, [{"t": head, "size": 12, "bold": True}], anchor=MSO_ANCHOR.MIDDLE)
    text(s, cx + 0.2, cy + 0.55, 4.15, 1.15, [{"t": it, "size": 9.5, "bullet": True, "bullet_color": col, "space_after": 2, "line": 1.0} for it in items])
text(s, 6.0, 5.27, 3.55, 0.2, [{"t": "* added in the build phase (Dec 1–6)", "size": 8, "color": MUTED, "align": PP_ALIGN.RIGHT}])

# =============== Slide 9: Gemini Enterprise + agent design ===============
s = S[8]
set_title(s, "How does your solution use Gemini Enterprise, and how is the agent designed to work?")
text(s, 0.45, 1.5, 4.4, 0.3, [{"t": "THE AGENT LOOP", "size": 9, "bold": True, "color": BLUE}])
loop3 = [("Model proposes", "Gemini Live understands the question and picks tools", BLUE),
         ("Code proves", "Gates check tags, sources, lock-out, read-back", ORANGE),
         ("A person decides", "Technician says yes; senior approves tips; supervisor approves critical work", GREEN)]
for i, (h_, b_, col) in enumerate(loop3):
    yy = 1.85 + i * 0.7
    circle(s, 0.45, yy, 0.46, str(i + 1), fill=col, size=13)
    text(s, 1.05, yy - 0.04, 3.7, 0.56, [{"t": h_, "size": 12, "bold": True, "space_after": 0}, {"t": b_, "size": 9.5, "color": MUTED}])
groups = [("Know", "research (SOP + tips + history, one call) · cite"), ("Stay safe", "get_steps · confirm_isolation · escalate · danger words"),
          ("Act", "check_spares · draft / confirm / cancel work order"), ("Learn", "capture_learning"), ("Roles", "trainee · technician · senior · supervisor")]
box(s, 0.45, 3.98, 4.4, 1.3, fill=CARD)
text(s, 0.62, 4.02, 4.1, 1.22, [{"runs": [{"t": f"{g}: ", "bold": True}, {"t": t_, "color": MUTED}], "size": 9.5, "space_after": 2} for g, t_ in groups], anchor=MSO_ANCHOR.MIDDLE)

text(s, 5.2, 1.5, 4.3, 0.3, [{"t": "GEMINI ENTERPRISE COMPONENTS", "size": 9, "bold": True, "color": BLUE}])
ge = [("Live API on Gemini Enterprise Agent Platform", "Working"), ("Agent Search over the SOP PDFs in Cloud Storage", "Working"),
      ("Evaluation: 30 held-out noisy questions, scored in code", "Working"),
      ("Gemini Enterprise app: A2A agent + A2UI approval cards", "Built"),
      ("ADK agent on Agent Runtime, Sessions, Memory Bank", "Next"), ("Model Armor on inputs and tool outputs", "Next")]
yy = 1.85
for label, status in ge:
    box(s, 5.2, yy, 4.35, 0.4, fill=CARD)
    text(s, 5.32, yy, 3.25, 0.4, [{"t": label, "size": 9.5}], anchor=MSO_ANCHOR.MIDDLE)
    pill(s, 8.62, yy + 0.08, 0.8, status, GREEN_SOFT if status == "Working" else BLUE_SOFT, GREEN if status == "Working" else BLUE, size=8)
    yy += 0.46
text(s, 5.2, 5.07, 4.35, 0.3, [{"t": "The Gemini Enterprise app has no live voice-to-voice, so the real-time front end is our own app on Cloud Run.", "size": 8, "color": MUTED}])

# =============== Slide 10: cost ===============
s = S[9]
set_title(s, "Estimated implementation cost (optional):")
stats = [("$0.012", "Gemini Live per question, measured", "token counts on 30 held-out questions, ≈ ₹1"),
         ("0.98 s", "to the first spoken word, p50", "cited answer 3.8 s p50 · deployed on Cloud Run"),
         ("$312", "per month for one plant", "50 technicians × 20 questions × 26 shifts")]
for i, (big, label, sub) in enumerate(stats):
    cx = 0.45 + i * 3.1
    box(s, cx, 1.55, 2.92, 1.65, fill=CARD)
    text(s, cx + 0.22, 1.65, 2.6, 0.7, [{"t": big, "size": 30, "bold": True, "color": BLUE if i < 2 else ORANGE}], anchor=MSO_ANCHOR.MIDDLE)
    text(s, cx + 0.22, 2.35, 2.6, 0.8, [{"t": label, "size": 11, "bold": True, "space_after": 1}, {"t": sub, "size": 9, "color": MUTED}])
text(s, 0.45, 3.4, 9.1, 0.3, [{"t": "HOW THE NUMBERS ARE BUILT", "size": 9, "bold": True, "color": BLUE}])
text(s, 0.45, 3.7, 5.6, 1.6, [
    {"t": "Gemini 3.8 Live on Vertex AI (Cloud Billing catalog): audio $3 in / $12 out, text $0.75 in per million tokens. Each response re-bills its context, so cost is taken from Gemini’s own token counts.", "size": 10, "bullet": True, "space_after": 4},
    {"t": "The plant estimate is an assumption (usage × measured cost per answer), to be replaced by pilot data.", "size": 10, "bullet": True, "space_after": 4},
    {"t": "Agent Search: $1.50 per 1,000 searches, first 10,000 a month free. Cloud Run and Cloud Storage are small at this scale. Gemini Enterprise is per seat.", "size": 10, "bullet": True},
])
box(s, 6.3, 3.7, 3.25, 1.55, fill=GREEN_SOFT)
text(s, 6.48, 3.75, 2.95, 1.45, [
    {"t": "ROI we will measure", "size": 11, "bold": True, "color": GREEN, "space_after": 3},
    {"t": "Minutes saved per fault × faults per month × downtime cost per minute, against the monthly running cost.", "size": 9.5, "color": INK, "line": 1.05},
], anchor=MSO_ANCHOR.MIDDLE)

# =============== Slide 11: requirements ===============
s = S[10]
set_title(s, "Add as per the requirements for the hackathon:")
reqs = [
    ("Live voice, natural turn-taking, at least one interruption", "Gemini Live barge-in: “ruko, spare hai?” mid-answer", "Working"),
    ("Code-switched speech with background noise", "Hinglish tested over pump-house noise; Tamil next", "Working"),
    ("Grounded answer, cross-language retrieval", "English SOP + approved tips answered in Hinglish, sources on screen", "Working"),
    ("A real backend action", "Spares check; work order raised in Jira Cloud", "Working"),
    ("Visible latency", "Latency badge on screen; p50 / p95 on the ops view", "Working"),
    ("Trust and safety: citations, spoken read-back", "Cite gate, read-back + “haan”, lock-out lock", "Working"),
    ("Value metrics: accuracy, completion, cost per query", "Ops: time to first word and cited answer, cost; 30-question eval next", "Partly"),
    ("Exceptions: duplicate, correction, cancel, approval", "Duplicate caught; redraft on “nahi”; cancel by voice; supervisor routing", "Working"),
    ("Hand-off to a person", "Danger words stop the job; escalate_to_senior when nothing approved fits", "Working"),
    ("Bonus: capture employees’ spoken knowledge", "capture_learning + senior approval + own recording", "Working"),
]
rows_n, cols_n = len(reqs) + 1, 3
tbl = s.shapes.add_table(rows_n, cols_n, Inches(0.45), Inches(1.5), Inches(9.1), Inches(3.7)).table
tbl.columns[0].width = Inches(3.55)
tbl.columns[1].width = Inches(4.5)
tbl.columns[2].width = Inches(1.05)
hdr = ["PS01 asks for", "How Hunar shows it", "Status"]
for r in range(rows_n):
    tbl.rows[r].height = Inches(0.335)
    for c in range(cols_n):
        cell = tbl.cell(r, c)
        cell.margin_left = cell.margin_right = Inches(0.08)
        cell.margin_top = cell.margin_bottom = Inches(0.02)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        val = hdr[c] if r == 0 else reqs[r - 1][c]
        cell.text = ""
        p = cell.text_frame.paragraphs[0]
        run = p.add_run()
        run.text = val
        f = run.font
        f.name, f.size = FONT, Pt(9 if r else 9.5)
        f.bold = r == 0 or c == 2
        f.color.rgb = WHITE if r == 0 else (GREEN if (c == 2 and val == "Working") else (ORANGE if c == 2 else INK))
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK if r == 0 else (CARD if r % 2 else WHITE)
# drop the default table style banding look
tblPr = tbl._tbl.tblPr
tblPr.set("bandRow", "0")
tblPr.set("firstRow", "0")

prs.save(OUT)
print("saved", OUT)
