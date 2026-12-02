"""Tiny ElevenLabs helper (after takumi-no-koe/film/audio/tools/el.py). Never prints the key.

The key comes from ELEVENLABS_API_KEY in the environment, then hunar/.env, then okaeri/.env (the key the
takumi-no-koe film pipeline uses; the owner said to use it). Every call is logged to audio/logs/api_log.jsonl
without the key.
"""
import datetime
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE.parent / "logs" / "api_log.jsonl"
KEY_FILES = [HERE.parents[2] / ".env", Path("/home/azureuser/hackathons/okaeri/.env")]


def key() -> str:
    if os.environ.get("ELEVENLABS_API_KEY"):
        return os.environ["ELEVENLABS_API_KEY"].strip()
    for p in KEY_FILES:
        if p.is_file():
            for line in p.read_text().splitlines():
                line = line.strip()
                if line.startswith("ELEVENLABS_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("no ELEVENLABS_API_KEY (set it in hunar/.env)")


def log(entry: dict) -> None:
    entry["ts"] = datetime.datetime.now().astimezone().isoformat()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def call(method: str, path: str, body=None, query: str = "", timeout: int = 300):
    url = "https://api.elevenlabs.io" + path + (("?" + query) if query else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"xi-api-key": key(), "Content-Type": "application/json"})
    t0 = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        raw = r.read()
        hdrs = {k: v for k, v in r.headers.items() if k.lower() != "set-cookie"}
        entry = {"method": method, "path": path, "query": query, "status": r.status,
                 "elapsed_s": round(time.time() - t0, 2), "bytes": len(raw),
                 "request": body if not (isinstance(body, dict) and "text" in body and len(json.dumps(body)) > 4000) else "(long)"}
        log(entry)
        return r.status, hdrs, raw
    except urllib.error.HTTPError as e:
        raw = e.read()
        log({"method": method, "path": path, "query": query, "request": body, "status": e.code,
             "elapsed_s": round(time.time() - t0, 2), "error": raw.decode("utf-8", "replace")[:4000]})
        return e.code, {}, raw


def get_json(path: str, query: str = ""):
    s, _, raw = call("GET", path, query=query)
    if s != 200:
        raise SystemExit(f"GET {path} -> {s}: {raw[:400]!r}")
    return json.loads(raw)


def credits() -> dict:
    d = get_json("/v1/user/subscription")
    return {k: d.get(k) for k in ("tier", "character_count", "character_limit", "status")}


if __name__ == "__main__":
    print(credits())
