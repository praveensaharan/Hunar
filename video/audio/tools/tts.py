#!/usr/bin/env python3
"""Speak every cue in script.json with ElevenLabs -> audio/vo/<cue>.wav + audio/vo/<cue>.json (length, word times).

Each cue's `tts` (or its `text`) is split into one chunk per shown word, so the character timings ElevenLabs returns
give a start and end for every word on screen. The audio is trimmed to the speech, levelled to one loudness and
written as 48 kHz stereo. Cached: a cue is spoken again only if its text, voice or model changed (or with --force).

  tts.py                     all cues
  tts.py a_ask h_ack         just these
  tts.py --force n_hook      speak again even if cached
  tts.py --model eleven_multilingual_v2
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import el  # noqa: E402

ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[2])
S = json.loads((ROOT / "script.json").read_text())
VOICES = ROOT / "audio" / "voices.json"
RAW = ROOT / "audio" / "raw"
VO = ROOT / "audio" / "vo"
SR = 48000
TARGET_RMS_DB = -19.0


def v3_stability(x: float) -> float:
    return 0.0 if x < 0.25 else 0.5 if x < 0.75 else 1.0


def library_id(role: str, v: dict) -> str:
    """Shared voices may need adding to the account before the API takes them; do it once and remember the id."""
    if v.get("library_voice_id"):
        return v["library_voice_id"]
    if not v.get("public_owner_id"):
        return v["voice_id"]
    s, _, raw = el.call("POST", f"/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}", {"new_name": f"Hunar film · {role}"})
    if s != 200:
        raise SystemExit(f"could not add the shared voice for {role}: {s} {raw[:300]!r}")
    vid = json.loads(raw)["voice_id"]
    allv = json.loads(VOICES.read_text())
    allv[role]["library_voice_id"] = vid
    VOICES.write_text(json.dumps(allv, ensure_ascii=False, indent=1))
    return vid


def synth(role: str, voice: dict, text: str, model: str, vs: dict):
    body = {"text": text, "model_id": model, "voice_settings": vs}
    vid = voice.get("library_voice_id") or voice["voice_id"]
    s, _, raw = el.call("POST", f"/v1/text-to-speech/{vid}/with-timestamps", body, query="output_format=mp3_44100_192", timeout=180)
    if s in (400, 404) and b"voice" in raw.lower() and not voice.get("library_voice_id"):
        vid = library_id(role, voice)
        s, _, raw = el.call("POST", f"/v1/text-to-speech/{vid}/with-timestamps", body, query="output_format=mp3_44100_192", timeout=180)
    if s != 200:
        return None, f"{s} {raw[:400].decode('utf-8', 'replace')}"
    return json.loads(raw), None


def decode(mp3: bytes) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", "-", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       input=mp3, capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def chunk_times(text: str, chunks: list[str], prefix: str, al: dict | None, speech_dur: float):
    """Start/end of each chunk from the character alignment; proportional by length if it doesn't line up."""
    body = " ".join(chunks)
    spans, pos = [], 0
    for c in chunks:
        spans.append((pos, pos + len(c)))
        pos += len(c) + 1
    if al:
        chars = al.get("characters") or []
        st, en = al.get("character_start_times_seconds") or [], al.get("character_end_times_seconds") or []
        joined = "".join(chars)
        base = joined.find(body)
        if base >= 0 and len(st) == len(chars):
            out = []
            for a, b in spans:
                ks = [k for k in range(base + a, base + b) if chars[k].strip()]
                if not ks:
                    ks = [base + a]
                out.append((st[ks[0]], en[ks[-1]]))
            return out, True
    # fallback: spread the words over the speech by length
    w = [max(1, len(c)) for c in chunks]
    tot = sum(w) + 0.6 * len(chunks)
    out, t = [], 0.0
    for x in w:
        d = speech_dur * (x + 0.6) / tot
        out.append((t, t + d * 0.9))
        t += d
    return out, False


def process(cid: str, cue: dict, res: dict, model: str, prefix: str, chunks: list[str], voice_name: str) -> dict:
    mp3 = base64.b64decode(res["audio_base64"])
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / f"vo_{cid}.mp3").write_bytes(mp3)
    (RAW / f"vo_{cid}.align.json").write_text(json.dumps({k: res.get(k) for k in ("alignment", "normalized_alignment")}, ensure_ascii=False))
    x = decode(mp3)
    n = len(x)
    # where the speech is: energy above -45 dBFS in 10 ms windows
    hop = SR // 100
    env = np.sqrt(np.mean(x[: n - n % hop].reshape(-1, hop, 2) ** 2, axis=(1, 2)) + 1e-12)
    loud = np.where(20 * np.log10(env) > -45)[0]
    e0, e1 = (loud[0] * hop / SR, (loud[-1] + 1) * hop / SR) if len(loud) else (0.0, n / SR)
    times, aligned = chunk_times(prefix + " ".join(chunks), chunks, prefix, res.get("alignment"), e1 - e0)
    if not aligned:
        times = [(a + e0, b + e0) for a, b in times]
    t0 = max(0.0, min(e0, times[0][0]) - 0.04)
    t1 = min(n / SR, (e1 if times[-1][1] > e1 + 0.1 else max(e1, times[-1][1])) + 0.12)
    y = x[int(t0 * SR): int(t1 * SR)].copy()
    tempo = float(S["voices"][cue["voice"]].get("tempo", 1.0))
    if abs(tempo - 1.0) > 1e-3:
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                            "-af", f"rubberband=tempo={tempo}:pitchq=quality:formant=preserved", "-f", "f32le", "-"],
                           input=y.astype(np.float32).tobytes(), capture_output=True, check=True)
        y = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
    rms = float(np.sqrt(np.mean(y ** 2)) + 1e-9)
    y *= 10 ** ((TARGET_RMS_DB - 20 * np.log10(rms)) / 20)
    pk = float(np.abs(y).max())
    if pk > 0.89:
        y *= 0.89 / pk
    k = int(0.01 * SR)
    y[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
    y[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
    VO.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(VO / f"{cid}.wav")], input=y.astype(np.float32).tobytes(), check=True)
    shown = cue["text"].split()
    words = [{"w": w, "s": round(max(0.0, a - t0) / tempo, 3), "e": round(min(len(y) / SR, max(0.0, b - t0) / tempo), 3)}
             for w, (a, b) in zip(shown, times)]
    meta = {"text": cue["text"], "tts": cue.get("tts"), "voice": cue["voice"], "voice_name": voice_name, "model": model,
            "dur": round(len(y) / SR, 3), "aligned": aligned, "tempo": tempo, "words": words}
    (VO / f"{cid}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cues", nargs="*")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--model", default="eleven_v3")
    ap.add_argument("--reprocess", action="store_true", help="rebuild wav/json from audio/raw (no API) where the text is unchanged")
    a = ap.parse_args()
    voices = json.loads(VOICES.read_text())
    todo = a.cues or list(S["cues"])
    for cid in todo:
        cue = S["cues"][cid]
        role = cue["voice"]
        voice = voices[role]
        meta_p = VO / f"{cid}.json"
        if a.reprocess and meta_p.is_file() and (RAW / f"vo_{cid}.mp3").is_file():
            m = json.loads(meta_p.read_text())
            if m.get("text") == cue["text"] and m.get("tts") == cue.get("tts") and m.get("voice_name") == voice["name"]:
                al = json.loads((RAW / f"vo_{cid}.align.json").read_text())
                res = {"audio_base64": base64.b64encode((RAW / f"vo_{cid}.mp3").read_bytes()).decode(), **al}
                ch = cue["tts"].split("|") if "tts" in cue else cue["text"].split()
                pre = cue.get("v3", "") if m["model"] == "eleven_v3" else ""
                meta = process(cid, cue, res, m["model"], pre, ch, voice["name"])
                print(f"{cid:9s} {meta['dur']:.2f}s  reprocessed (tempo {meta['tempo']})")
                continue
        if meta_p.is_file() and not a.force and not a.reprocess:
            m = json.loads(meta_p.read_text())
            if m.get("text") == cue["text"] and m.get("tts") == cue.get("tts") and m.get("voice_name") == voice["name"]:
                print(f"{cid:9s} cached  {m['dur']:.2f}s")
                continue
        chunks = cue["tts"].split("|") if "tts" in cue else cue["text"].split()
        if len(chunks) != len(cue["text"].split()):
            print(f"WARN {cid}: {len(chunks)} tts chunks for {len(cue['text'].split())} shown words", file=sys.stderr)
        role_cfg = S["voices"][role]
        model = a.model
        res = err = None
        for m in [model] + [x for x in ("eleven_multilingual_v2",) if x != model]:
            prefix = cue.get("v3", "") if m == "eleven_v3" else ""
            st = role_cfg.get("stability", 0.5)
            vs = {"stability": v3_stability(st) if m == "eleven_v3" else st, "similarity_boost": 0.8,
                  "style": role_cfg.get("style", 0.2), "use_speaker_boost": True}
            if m == "eleven_v3":
                vs = {"stability": vs["stability"], "similarity_boost": 0.8}
            res, err = synth(role, voice, prefix + " ".join(chunks), m, vs)
            if res:
                model = m
                break
            print(f"WARN {cid}: {m} failed: {err}", file=sys.stderr)
        if not res:
            raise SystemExit(f"{cid}: no model worked")
        meta = process(cid, cue, res, model, prefix, chunks, voice["name"])
        print(f"{cid:9s} {meta['dur']:.2f}s  {model}  aligned={meta['aligned']}  {voice['name']}")


if __name__ == "__main__":
    main()
