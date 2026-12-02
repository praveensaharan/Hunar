#!/usr/bin/env python3
"""script.json + the voice files -> stage/js/timeline.js (window.TL) and audio/plan.json.

Each scene's items play one after another: a cue lasts as long as its voice file (audio/vo/<cue>.json, written by
audio/tools/tts.py), a pause or a beat as long as it says. Until a voice exists its length is estimated from the
text, so the picture can be built and previewed before any audio is made. Rerun after every tts.py run.

  make_timeline.py            -> stage/js/timeline.js, audio/plan.json
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parent)  # FILM_DIR: another film folder (video/social)
S = json.loads((ROOT / "script.json").read_text())
VO = ROOT / "audio" / "vo"
FPS = S["fps"]


def snap(t: float) -> float:
    """Times land on frame boundaries so picture and sound agree to the frame."""
    return round(round(t * FPS) / FPS, 4)


def words_of(cue: dict) -> list[str]:
    return cue["text"].split()


def estimate(cue: dict) -> dict:
    ws = words_of(cue)
    hindi = "tts" in cue
    per = 0.36 if hindi else 0.34
    weights = [0.55 + len(re.sub(r"\W", "", w)) / 6 for w in ws]
    total = max(0.8, per * sum(weights) / (sum(weights) / len(ws)) + 0.15)
    out, t = [], 0.05
    k = (total - 0.1) / sum(weights)
    for w, g in zip(ws, weights):
        out.append({"w": w, "s": round(t, 3), "e": round(t + g * k * 0.92, 3)})
        t += g * k
    return {"dur": round(total, 3), "words": out, "estimated": True}


def voice_info(cid: str, cue: dict) -> dict:
    meta = VO / f"{cid}.json"
    v = None
    if meta.is_file():
        m = json.loads(meta.read_text())
        if m.get("text") == cue["text"] and m.get("tts") == cue.get("tts"):
            v = {"dur": m["dur"], "words": m["words"], "estimated": False}
        else:
            print(f"WARN: {cid}: voice file is for older text, estimating", file=sys.stderr)
    v = v or estimate(cue)
    cut = cue.get("cut")  # {"word": k, "after": s}: the line is talked over, so it stops `after` s into word k
    if cut:
        k = int(cut["word"])
        v["dur"] = round(v["words"][k]["s"] + float(cut.get("after", 0.1)), 3)
        v["words"] = [dict(w, e=min(w["e"], v["dur"])) for w in v["words"][: k + 1]]
    return v


def main() -> None:
    cues_out, scenes_out, beats = {}, {}, {}
    t = 0.0
    for sc in S["scenes"]:
        start = t
        for it in sc["items"]:
            if "pause" in it:
                t += it["pause"]
            elif "beat" in it:
                beats[it["beat"]] = {"start": snap(t), "end": snap(t + it["dur"])}
                t += it["dur"]
            else:
                cid = it["cue"]
                cue = S["cues"][cid]
                v = voice_info(cid, cue)
                st = snap(t)
                cues_out[cid] = {
                    "start": st, "end": snap(st + v["dur"]), "dur": v["dur"], "voice": cue["voice"],
                    "who": cue.get("who", ""), "text": cue["text"], "en": cue.get("en", ""),
                    "words": [{"w": w["w"], "s": round(st + w["s"], 3), "e": round(st + w["e"], 3)} for w in v["words"]],
                    "estimated": v["estimated"], "scene": sc["id"],
                }
                t = st + v["dur"]
        if "len" in sc:  # a fixed length (seconds), so cuts land on the music's beat; overflow rounds up to the grid
            grid = float(S.get("grid", 0.5))
            need = t - start
            L = max(float(sc["len"]), math.ceil(need / grid - 1e-6) * grid)
            if L > sc["len"] + 1e-6:
                print(f"WARN: scene {sc['id']} needs {need:.2f} s, longer than len {sc['len']}: {L:.2f} s", file=sys.stderr)
            t = start + L
        scenes_out[sc["id"]] = {"start": snap(start), "end": snap(t)}
    duration = snap(t)

    def resolve(expr: str) -> float:
        m = re.fullmatch(r"([a-z0-9_]+)\.(start|end|w\d+)([+-]\d+(?:\.\d+)?)?", expr)
        if not m:
            raise SystemExit(f"bad anchor {expr!r}")
        name, edge, off = m.group(1), m.group(2), float(m.group(3) or 0)
        src = cues_out.get(name) or scenes_out.get(name) or beats.get(name)
        if src is None:
            raise SystemExit(f"unknown anchor {name!r} in {expr!r}")
        if edge.startswith("w"):
            i = int(edge[1:])
            base = src["words"][i]["s"]
        else:
            base = src[edge]
        return snap(base + off)

    sfx = {k: {"at": resolve(v["at"]), "gain": v.get("gain", 0)} for k, v in S["sfx"].items()}
    amb = S.get("ambience")
    ambience = None
    if amb:
        a0 = resolve(amb["from"])
        a1 = resolve(amb["to"])
        ambience = {"from": a0, "to": a1, "gain": amb.get("gain", -24)}
    music = S["music"]
    sections = []
    for k, sec in enumerate(music["sections"]):
        a = resolve(sec["from"])
        b = resolve(music["sections"][k + 1]["from"]) if k + 1 < len(music["sections"]) else duration
        sections.append({"name": sec["name"], "start": a, "end": b, "styles": sec["styles"]})

    tl = {"duration": duration, "fps": FPS, "scenes": scenes_out, "cues": cues_out, "beats": beats, "sfx": sfx,
          "ambience": ambience, "estimated": any(c["estimated"] for c in cues_out.values())}
    js = ("/* generated by video/make_timeline.py from script.json and the voice files; do not edit */\n"
          f"window.TL = {json.dumps(tl, ensure_ascii=False, indent=1)};\n")
    (ROOT / "stage" / "js" / "timeline.js").write_text(js)
    plan = {"duration": duration, "sfx": sfx, "ambience": ambience, "music_sections": sections,
            "dialog": [{"clip": cid, "film_at": c["start"], "dur": c["dur"]} for cid, c in cues_out.items()]}
    (ROOT / "audio" / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    est = sum(c["estimated"] for c in cues_out.values())
    print(f"duration {duration:.3f} s = {round(duration * FPS)} frames; {len(cues_out)} cues ({est} estimated), "
          f"{len(sfx)} sfx")
    for sid, s in scenes_out.items():
        print(f"  {sid:7s} {s['start']:6.2f} - {s['end']:6.2f}  ({s['end'] - s['start']:.2f} s)")


if __name__ == "__main__":
    main()
