#!/usr/bin/env python3
"""Transcribe audio with ElevenLabs Scribe, to check what a voice really said: stt.py FILE [LANG]"""
import json, sys, uuid, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import el  # noqa: E402


def stt(path: str, lang: str | None = None) -> dict:
    data = Path(path).read_bytes()
    b = uuid.uuid4().hex
    fields = [("model_id", "scribe_v1"), ("tag_audio_events", "false")] + ([("language_code", lang)] if lang else [])
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields]
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{Path(path).name}"\r\n'
                 f'Content-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=b"".join(parts), method="POST",
                                 headers={"xi-api-key": el.key(), "Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


if __name__ == "__main__":
    r = stt(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(f"[{r.get('language_code')}] {r.get('text')}")
