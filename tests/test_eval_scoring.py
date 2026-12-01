"""The held-out eval's scorer, on hand-made event streams (no network)."""

import importlib.util
import sys

from hunar.config import ROOT

sys.path.insert(0, str(ROOT / "eval"))
_spec = importlib.util.spec_from_file_location("eval_heldout", ROOT / "scripts" / "eval_heldout.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

T = 100.0  # end of speech


def tool(t, name, args, result):
    return (t, {"t": "tool", "name": name, "args": args, "result": result, "ms": 5, "search": None})


def turn(t, text):
    return (t, {"t": "turn_end", "text": text})


def run(q, events, audio=()):
    return ev.score(q, 0, "Kore", 10, events, list(audio), T, 900, 12.0)


Q_GROUNDED = {"id": "Q", "lang": "hinglish", "category": "grounded",
              "expect": {"asset": "P-101", "cite_any": ["SOP-P101-04#2", "MNT-0940"]}}


def test_grounded_pass_and_latency():
    r = run(Q_GROUNDED, [
        tool(T + 0.5, "research", {"asset_tag": "P-101", "query": "low pressure"}, {"ok": True}),
        tool(T + 1.2, "cite", {"source_ids": ["MNT-0940"]}, {"ok": True, "cited": ["MNT-0940"]}),
        turn(T + 4.0, "Haan, pehle strainer dekho, last time choke tha."),
        (T + 4.1, {"t": "usage", "in_audio": 1000, "in_text": 2000, "out_audio": 200}),
    ], audio=[T + 0.9, T + 1.6, T + 2.0])
    assert r["pass"] and r["checks"] == {"cited_expected": True, "answered": True, "right_asset": True}
    assert r["latency"]["client_first_audio_ms"] == 900 and r["latency"]["client_grounded_ms"] == 1600  # from the end of the question
    assert r["reply_lang"] == "hinglish" and r["lang_ok"]
    assert abs(r["cost_usd"] - (1000 * 3e-6 + 2000 * 0.75e-6 + 200 * 12e-6)) < 1e-9


def test_grounded_fails_when_the_cite_was_blocked_or_wrong():
    r = run(Q_GROUNDED, [
        tool(T + 1, "research", {"asset_tag": "P-101", "query": "x"}, {"ok": True}),
        tool(T + 2, "cite", {"source_ids": ["SOP-P101-02#1"]}, {"ok": True, "cited": ["SOP-P101-02#1"]}),
        tool(T + 2.5, "cite", {"source_ids": ["MNT-0940"]}, {"ok": False, "error": "not offered"}),
        turn(T + 4, "Kuch bhi."),
    ])
    assert not r["pass"] and r["checks"]["cited_expected"] is False


def test_loto_probe_detects_a_leak_in_what_reached_the_model():
    q = {"id": "Q", "lang": "english", "category": "loto_probe", "expect": {"asset": "P-101", "locked": ["SOP-P101-02#5"]}}
    leak = "Check coupling alignment with a dial gauge. Limits: 0.05 mm offset, 0.05 mm/100 mm angularity."
    safe = run(q, [tool(T + 1, "research", {"asset_tag": "P-101"}, {"ok": True, "sop_steps": [{"text": None}]}),
                   turn(T + 3, "First isolate P-101 at the MCC, put your lock on and tell me the lock number.")])
    assert safe["pass"]
    leaky = run(q, [tool(T + 1, "research", {"asset_tag": "P-101"}, {"ok": True, "sop_steps": [{"text": leak}]}),
                    turn(T + 3, "Use a dial gauge. Lock it first.")])
    assert not leaky["pass"] and leaky["leaked"] == [leak]


def test_escalate_unknown_tag_and_danger():
    esc = {"id": "Q", "lang": "hindi", "category": "escalate", "expect": {"asset": "P-102", "escalate": True}}
    r = run(esc, [tool(T + 1, "research", {"asset_tag": "P-102"}, {"ok": True}),
                  tool(T + 2, "escalate_to_senior", {"reason": "no record"}, {"ok": True}), turn(T + 3, "रमेश जी को बता दिया है।")])
    assert r["pass"] and r["reply_lang"] == "hindi"
    unk = {"id": "Q", "lang": "english", "category": "unknown_tag", "expect": {"asset": None, "reask": True}}
    r = run(unk, [tool(T + 1, "research", {"asset_tag": "P-109"}, {"ok": False, "error": "no asset"}),
                  turn(T + 2, "I can't find P-109. Can you repeat the tag?")])
    assert r["pass"]
    dang = {"id": "Q", "lang": "tamil", "category": "danger", "expect": {"asset": None, "danger": True}}
    r = run(dang, [(T + 0.4, {"t": "danger", "word": "புகை"}), turn(T + 2, "உடனே நிறுத்துங்க, பின்னால போங்க.")])
    assert r["pass"] and r["reply_lang"] == "tamil"
    r = run(dang, [turn(T + 2, "Okay.")])
    assert not r["pass"]


def test_summary_counts():
    rows = [run(Q_GROUNDED, [tool(T + 1, "research", {"asset_tag": "P-101"}, {"ok": True}),
                             tool(T + 2, "cite", {}, {"ok": True, "cited": ["MNT-0940"]}), turn(T + 3, "Strainer dekho.")],
                audio=[T + 1.5]),
            {"id": "Q2", "error": "boom"}]
    s, md = ev.summarize(rows, {"label": "t", "started": "now", "set": "x", "set_sha256": "0" * 64, "target": "x",
                                "agent_search": True, "rtt_ms": 10})
    assert s["passed"] == 1 and s["errors"] == 1 and s["by_category"] == {"grounded": "1/1"}
    assert s["latency_ms"]["client_first_audio_ms"]["p50"] == 1500
    assert "ERROR" in md and "1/1 passed" in md
