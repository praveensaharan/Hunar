#!/usr/bin/env python3
"""Deterministic frame renderer for the 匠の声 film.

Every output frame i is `await __film.seek(i/60)` on a paused GSAP timeline, then a
CDP screenshot. N workers (own Chromium each) render contiguous chunks into H.264
segments, which are then concat-copied.

  render.py                         full film -> film/out/video.mp4
  render.py --from 17 --to 39       a range (seconds, film time)
  render.py --step 30               preview: every 30th frame (encoded at 60/30 fps, same duration)
  render.py --still 4.2 13.5        PNG stills -> film/out/stills/
  render.py --manifest              dump __film.manifest() -> film/out/manifest.json (--manifest-out PATH)
  (the film length always comes from window.__film.duration; full render = round(duration*60) frames)
  render.py --page render/test_stage/index.html   (path relative to film/, or absolute inside film/)
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import math
import multiprocessing as mp
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

FILM = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[1])  # video/, or FILM_DIR
OUT = FILM / "out"
W, H = (int(v) for v in os.environ.get("FILM_SIZE", "1920x1080").split("x"))  # FILM_SIZE=1080x1920: vertical
CHROME_ARGS = ["--force-color-profile=srgb", "--hide-scrollbars", "--disable-lcd-text",
               "--font-render-hinting=none", "--disable-gpu-vsync", "--mute-audio",
               "--disable-gpu",  # software compositing in-process: pixel-identical, less IPC, faster under load
               *os.environ.get("RENDER_CHROME_ARGS", "").split()]

# after seek(): optionally wait N animation frames before the capture (Page.captureScreenshot
# already forces a fresh composited frame; the stub test proves 0 is frame-exact, see README)
def seek_js(raf: int) -> str:
    wait = "".join("await new Promise(r => requestAnimationFrame(r));" for _ in range(raf))
    return ("async (t) => { const to = new Promise((_, rej) => setTimeout(() => rej(new Error('seek(' + t + ') timed out')), 20000));"
            f" await Promise.race([window.__film.seek(t), to]); {wait} return true; }}")


SEEK_JS = seek_js(2)  # stills / manifest: be conservative


# ---------------------------------------------------------------- http server
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".woff2": "font/woff2",
                      ".woff": "font/woff", ".json": "application/json", ".svg": "image/svg+xml",
                      ".wasm": "application/wasm"}

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "max-age=3600")
        super().end_headers()


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 256


def serve(root: Path) -> tuple[Server, int]:
    srv = Server(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def page_url(port: int, page: str) -> str:
    p = Path(page)
    if p.is_absolute():
        p = p.resolve().relative_to(FILM)
    return f"http://127.0.0.1:{port}/{p.as_posix()}"


# ---------------------------------------------------------------- browser
def open_page(pw, url: str):
    b = pw.chromium.launch(headless=True, args=CHROME_ARGS)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
            and errors.append(f"console: {m.text}"))
    page.on("response", lambda r: r.status >= 400 and errors.append(f"HTTP {r.status} {r.url.split('/', 3)[-1]}"))
    page.on("requestfailed", lambda r: errors.append(f"request failed {r.url.split('/', 3)[-1]}: {r.failure}"))
    page.goto(url, wait_until="load", timeout=120000)
    page.wait_for_function("() => window.__film && window.__film.ready", timeout=120000)
    page.evaluate("async () => { const r = window.__film.ready; await (typeof r === 'function' ? r() : r); return true; }")
    cdp = ctx.new_cdp_session(page)
    return b, page, cdp, errors


def shot(cdp, fmt: str, quality: int) -> bytes:
    params = {"format": fmt, "captureBeyondViewport": False}  # optimizeForSpeed measured slower
    if fmt == "jpeg":
        params["quality"] = quality
    return base64.b64decode(cdp.send("Page.captureScreenshot", params)["data"])


# ---------------------------------------------------------------- encode
def ffmpeg_segment(path: Path, in_fps: str, fmt: str, threads: int, preset: str) -> subprocess.Popen:
    codec = "mjpeg" if fmt == "jpeg" else "png"
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "image2pipe", "-c:v", codec, "-framerate", in_fps, "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-profile:v", "high", "-preset", preset, "-crf", "14",
           "-pix_fmt", "yuv420p", "-r", in_fps, "-fps_mode", "cfr", "-g", "120",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-threads", str(threads), "-an", str(path)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def worker(wid: int, url: str, frames: list[int], seg: str, in_fps: str, fmt: str, quality: int,
           threads: int, q, raf: int, preset: str) -> None:
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as pw:
            b, page, cdp, errors = open_page(pw, url)
            enc = ffmpeg_segment(Path(seg), in_fps, fmt, threads, preset)
            js = seek_js(raf)
            t_start = time.time()
            for k, i in enumerate(frames):
                page.evaluate(js, i / 60)
                enc.stdin.write(shot(cdp, fmt, quality))
                if (k + 1) % 30 == 0 or k + 1 == len(frames):
                    q.put(("progress", wid, k + 1, len(frames), time.time() - t_start))
            enc.stdin.close()
            rc = enc.wait()
            b.close()
            q.put(("done", wid, rc, list(dict.fromkeys(errors))[:20]))
    except Exception as e:  # report and let main fail loudly
        q.put(("error", wid, repr(e)))


def count_frames(p: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.strip()
    return int(r) if r.isdigit() else -1


def run_workers(url, chunks, ids, segs, in_fps, fmt, quality, threads, raf, preset, n_total, t0) -> list[int]:
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    procs = {k: ctx.Process(target=worker, args=(k, url, chunks[k], str(segs[k]), in_fps, fmt, quality, threads, q, raf, preset))
             for k in ids}
    for p in procs.values():
        p.start()
    done = {k: 0 for k in ids}
    base = sum(len(chunks[k]) for k in range(len(chunks)) if k not in ids)
    finished, failed, last_print = 0, [], 0.0
    while finished < len(ids):
        try:
            msg = q.get(timeout=300)
        except Exception:
            dead = [k for k, p in procs.items() if not p.is_alive() and k not in failed and done.get(k, 0) < len(chunks[k])]
            print(f"ERROR: no progress for 300 s (dead workers {dead})", file=sys.stderr)
            failed += [k for k in ids if done[k] < len(chunks[k]) and k not in failed]
            break
        if msg[0] == "progress":
            _, wid, k, tot, el = msg
            done[wid] = k
            now = time.time()
            if now - last_print > 5 or sum(done.values()) + base == n_total:
                last_print = now
                tot_done = sum(done.values())
                el_all = now - t0
                eta = el_all / tot_done * (n_total - base - tot_done) if tot_done else 0
                print(f"  {tot_done + base}/{n_total} frames  {el / k * 1000:.0f} ms/frame/worker  "
                      f"{el_all / tot_done * 1000:.0f} ms/frame wall  ETA {eta:.0f}s", flush=True)
        elif msg[0] == "done":
            finished += 1
            _, wid, rc, errs = msg
            if rc != 0:
                print(f"ERROR: worker {wid} ffmpeg rc={rc}", file=sys.stderr); failed.append(wid)
            for e in errs:
                print(f"  [worker {wid}] {e}", file=sys.stderr)
        elif msg[0] == "error":
            finished += 1
            print(f"ERROR: worker {msg[1]}: {msg[2]}", file=sys.stderr); failed.append(msg[1])
    for p in procs.values():
        p.join(timeout=30)
        if p.is_alive():
            p.kill()
    return failed


def run_render(url: str, i0: int, i1: int, step: int, workers: int, out: Path, fmt: str, quality: int,
               raf: int = 0, preset: str = "faster", full_frames: int | None = None) -> None:
    frames = list(range(i0, i1, step))
    n = len(frames)
    full_frames = full_frames or n
    in_fps = "60" if step == 1 else f"60/{step}"
    workers = max(1, min(workers, n // 10 or 1))
    chunk = math.ceil(n / workers)
    chunks = [frames[k * chunk:(k + 1) * chunk] for k in range(workers)]
    chunks = [c for c in chunks if c]
    segdir = OUT / f"segments_{out.stem}"   # per output, so a preview can run beside the full render
    shutil.rmtree(segdir, ignore_errors=True)
    segdir.mkdir(parents=True)
    segs = [segdir / f"seg_{k:02d}.mp4" for k in range(len(chunks))]
    threads = max(1, (os.cpu_count() or 4) // len(chunks))
    print(f"render {n} frames  t={i0/60:.3f}..{(i1)/60:.3f}s step={step}  workers={len(chunks)}  {fmt} raf={raf} x264={preset} -> {out}", flush=True)
    t0 = time.time()
    todo = list(range(len(chunks)))
    for attempt in range(2):
        failed_ids = run_workers(url, chunks, todo, segs, in_fps, fmt, quality, threads, raf, preset, n, t0)
        bad = [k for k in todo if k not in failed_ids and count_frames(segs[k]) != len(chunks[k])]
        for k in bad:
            print(f"ERROR: segment {k} has {count_frames(segs[k])} frames, expected {len(chunks[k])}", file=sys.stderr)
        todo = sorted(set(failed_ids) | set(bad))
        if not todo:
            break
        if attempt == 0:
            print(f"retrying chunks {todo} once", file=sys.stderr)
    if todo:
        sys.exit(f"render failed for chunks {todo}")
    el = time.time() - t0
    lst = segdir / "list.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segs))
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    print(f"done: {n} frames in {el:.1f}s = {el/n*1000:.1f} ms/frame wall "
          f"(full film {full_frames} frames ~ {el/n*full_frames/60:.1f} min)  -> {out}", flush=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                            "stream=r_frame_rate,nb_read_packets,width,height,pix_fmt:format=duration",
                            "-of", "compact", str(out)], capture_output=True, text=True).stdout.strip()
    print("  " + probe.replace("\n", "  "))


# ---------------------------------------------------------------- stills / manifest
def run_single(url: str, stills: list[float], manifest_out: Path | None) -> tuple[float, int]:
    """Stills and/or manifest from one browser; always returns the page's (duration, fps)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, page, cdp, errors = open_page(pw, url)
        dur, fps = page.evaluate("() => [Number(window.__film.duration), Number(window.__film.fps || 60)]")
        if manifest_out:
            m = page.evaluate("() => window.__film.manifest()")
            if abs(float(m.get("duration", dur)) - dur) > 1e-6:
                print(f"WARN: manifest duration {m.get('duration')} != __film.duration {dur}", file=sys.stderr)
            m.setdefault("duration", dur)
            m.setdefault("fps", fps)
            manifest_out.parent.mkdir(parents=True, exist_ok=True)
            manifest_out.write_text(json.dumps(m, ensure_ascii=False, indent=1))
            print(f"manifest -> {manifest_out}: duration {m['duration']} s @ {m['fps']} fps "
                  f"({round(float(m['duration']) * 60)} frames), {len(m.get('sfx', []))} sfx, {len(m.get('dialog', []))} dialog, "
                  f"music={m.get('music', {}).get('file')}")
        if stills:
            sd = OUT / "stills"
            sd.mkdir(parents=True, exist_ok=True)
            for t in stills:
                fi = round(t * 60)
                page.evaluate(SEEK_JS, fi / 60)
                p = sd / f"still_{fi/60:07.3f}.png"
                p.write_bytes(shot(cdp, "png", 100))
                print(f"still t={fi/60:.3f} -> {p}")
        for e in list(dict.fromkeys(errors))[:30]:
            print("  " + e, file=sys.stderr)
        b.close()
    return float(dur), int(fps)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="t_from", type=float, default=0.0)
    ap.add_argument("--to", dest="t_to", type=float, default=None)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--still", type=float, nargs="+")
    ap.add_argument("--manifest", action="store_true")
    ap.add_argument("--manifest-out", default=str(OUT / "manifest.json"))
    ap.add_argument("--page", default="stage/index.html")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=None, help="default film/out/video.mp4 (or preview_*.mp4 / range_*.mp4)")
    ap.add_argument("--png", action="store_true", help="lossless PNG frames instead of JPEG q95 (slower)")
    ap.add_argument("--quality", type=int, default=95)
    ap.add_argument("--raf", type=int, default=0, help="extra requestAnimationFrame waits after seek (default 0)")
    ap.add_argument("--preset", default="faster", help="x264 preset (default faster; medium costs ~1.5x CPU)")
    a = ap.parse_args()

    srv, port = serve(FILM)
    url = page_url(port, a.page)
    try:
        # duration/fps come from the page itself (window.__film), never hard-coded
        dur, fps = run_single(url, a.still or [], Path(a.manifest_out) if a.manifest else None)
        if a.still or a.manifest:
            if not (a.t_to is not None or a.step != 1 or a.t_from):
                return
        if fps != 60:
            sys.exit(f"page fps is {fps}; this renderer is built for 60")
        full = round(dur * 60)
        t_to = a.t_to if a.t_to is not None else dur
        i0, i1 = round(a.t_from * 60), min(round(t_to * 60), full)
        print(f"page duration {dur} s -> {full} frames", flush=True)
        if a.out:
            out = Path(a.out)
        elif a.step != 1:
            out = OUT / f"preview_step{a.step}.mp4"
        elif (i0, i1) != (0, full):
            out = OUT / f"range_{a.t_from:g}-{t_to:g}.mp4"
        else:
            out = OUT / "video.mp4"
        run_render(url, i0, i1, a.step, a.workers, out, "png" if a.png else "jpeg", a.quality, a.raf, a.preset, full)
    finally:
        srv.shutdown()


if __name__ == "__main__":
    main()
