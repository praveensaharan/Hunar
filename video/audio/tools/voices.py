#!/usr/bin/env python3
"""Pick an ElevenLabs voice for each role in script.json -> audio/voices.json (edit that file to swap a voice).

Looks in the account's own voices first, then the shared Voice Library (Indian accent / Hindi), and takes the most
used match for each role. `--list ROLE` prints the candidates instead, with their preview URLs.

  voices.py            -> audio/voices.json (keeps roles already chosen)
  voices.py --list hunar
  voices.py --redo ramesh
"""
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import el  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "audio" / "voices.json"

# what to search for, per role: shared-library filters, then words that should appear in the description
WANT = {
    "narrator": [{"language": "en", "accent": "indian", "gender": "male"}, ["deep", "calm", "narrat", "documentary", "warm", "mature"]],
    "hunar":    [{"language": "hi", "gender": "female", "age": "young"}, ["warm", "clear", "conversational", "friendly", "calm", "soft"]],
    "arjun":    [{"language": "hi", "gender": "male", "age": "young"}, ["conversational", "casual", "natural", "friendly", "everyday"]],
    "ramesh":   [{"language": "hi", "gender": "male", "age": "old"}, ["deep", "old", "mature", "gravel", "wise", "warm", "grand"]],
    "ravi":     [{"language": "hi", "gender": "male", "age": "young"}, ["energetic", "excited", "young", "expressive", "lively"]],
}


def shared(filters: dict, page_size: int = 60) -> list[dict]:
    q = urllib.parse.urlencode({**filters, "page_size": page_size, "sort": "usage_character_count_1y"})
    try:
        return el.get_json("/v1/shared-voices", q).get("voices", [])
    except SystemExit as e:
        print("shared-voices:", e, file=sys.stderr)
        return []


def score(v: dict, words: list[str]) -> float:
    text = " ".join(str(v.get(k, "")) for k in ("name", "description", "descriptive", "use_case", "accent")).lower()
    hits = sum(w in text for w in words)
    usage = float(v.get("usage_character_count_1y") or 0) ** 0.25
    return hits * 40 + usage


def candidates(role: str) -> list[dict]:
    filters, words = WANT[role]
    out = shared(filters)
    if not out and "age" in filters:
        out = shared({k: v for k, v in filters.items() if k != "age"})
    return sorted(out, key=lambda v: -score(v, words))


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--list"]:
        for v in candidates(args[1])[:15]:
            print(f"{v['voice_id']}  {v.get('name')!r:40} {v.get('gender')}/{v.get('age')}/{v.get('accent')}/{v.get('language')}  "
                  f"uses={v.get('usage_character_count_1y')}  {str(v.get('description'))[:90]!r}  {v.get('preview_url')}")
        return
    chosen = json.loads(OUT.read_text()) if OUT.is_file() else {}
    redo = set(args[1:]) if args[:1] == ["--redo"] else set()
    used = {c["voice_id"] for r, c in chosen.items() if r not in redo}
    for role in WANT:
        if role in chosen and role not in redo:
            continue
        for v in candidates(role):
            if v["voice_id"] in used:
                continue
            chosen[role] = {"voice_id": v["voice_id"], "public_owner_id": v.get("public_owner_id"), "name": v.get("name"),
                            "meta": {k: v.get(k) for k in ("gender", "age", "accent", "language", "descriptive", "use_case")},
                            "description": (v.get("description") or "")[:300], "preview_url": v.get("preview_url")}
            used.add(v["voice_id"])
            break
        else:
            print(f"no voice found for {role}", file=sys.stderr)
    OUT.write_text(json.dumps(chosen, ensure_ascii=False, indent=1))
    for role, c in chosen.items():
        print(f"{role:9s} {c['voice_id']}  {c['name']!r}  {c['meta']}")


if __name__ == "__main__":
    main()
