"""Plant data (assets, SOPs, spares) plus live state (know-how, work orders, events).

Seed files under seed/ never change at runtime. Runtime state lives in the data
folder as JSON so the demo can be reset and inspected.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .audio import pcm_to_wav
from .manuals import load_catalog


def _now() -> float:
    return time.time()


@dataclass
class KnowHow:
    """A senior's approved rule of thumb, or a technician's finding waiting for approval."""

    id: str
    asset_tag: str
    text: str  # English, one sentence
    quote: str = ""  # the speaker's own words
    said_by: str = ""
    status: str = "pending"  # pending | approved | rejected
    approved_by: str = ""
    clip: str | None = None
    clip_seconds: float = 0.0
    synthetic_clip: bool = False
    source: str = "technician"  # seed | technician
    quote_score: float = 0.0
    created_at: float = field(default_factory=_now)
    decided_at: float | None = None


@dataclass
class WorkOrder:
    id: str
    key: str  # e.g. MNT-1001, the ticket number in the maintenance system
    asset_tag: str
    problem: str
    action: str
    parts: list[dict]
    priority: str
    status: str  # draft | pending_approval | raised | rejected | cancelled | superseded
    readback: str
    isolation_lock: str | None = None
    requested_by: str = ""
    requested_role: str = ""
    approval_reason: str = ""
    approved_by: str = ""
    created_at: float = field(default_factory=_now)
    raised_at: float | None = None
    closed_at: float | None = None  # cancelled, rejected or superseded
    # Jira Cloud (hunar/jira.py): once the issue exists, `key` becomes the Jira key and `local_key` keeps Hunar's own.
    local_key: str = ""
    jira_key: str | None = None
    jira_url: str | None = None
    jira_status: str = ""  # "" (Jira off or not raised) | pending | synced | failed | commented | closed
    jira_error: str = ""


@dataclass
class Alert:
    """A danger report or a request for the senior's help, shown on the Approvals screen."""

    id: str
    kind: str  # danger | help
    text: str
    reported_by: str
    asset_tag: str = ""
    status: str = "open"  # open | acknowledged
    acknowledged_by: str = ""
    created_at: float = field(default_factory=_now)
    acknowledged_at: float | None = None


class Store:
    def __init__(self, data_dir: Path, seed_dir: Path):
        self.dir, self.seed = Path(data_dir), Path(seed_dir)
        self.clips = self.dir / "clips"
        self.clips.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

        self.plant = json.loads((self.seed / "plant.json").read_text("utf-8"))
        self.assets = {a["tag"]: a for a in json.loads((self.seed / "assets.json").read_text("utf-8"))}
        self.spares = json.loads((self.seed / "spares.json").read_text("utf-8"))
        self.sops = load_sops(self.seed / "sops")
        self.people = {p["id"]: p for p in self._seed_json("people.json", [])}
        self.history = self._seed_json("history.json", [])
        self.manuals = load_catalog(self.seed / "manuals.json")  # makers' manuals search_manual may quote, by PDF name

        self._kh_path = self.dir / "know_how.json"
        self._wo_path = self.dir / "work_orders.json"
        self._ev_path = self.dir / "events.jsonl"
        self._al_path = self.dir / "alerts.json"
        if self._kh_path.exists():
            self.know_how = {k["id"]: KnowHow(**k) for k in json.loads(self._kh_path.read_text("utf-8"))}
        else:
            seed_kh = self.seed / "know_how.json"
            rows = json.loads(seed_kh.read_text("utf-8")) if seed_kh.exists() else []
            self.know_how = {k["id"]: KnowHow(**k) for k in rows}
        self.work_orders = (
            {w["id"]: WorkOrder(**w) for w in json.loads(self._wo_path.read_text("utf-8"))}
            if self._wo_path.exists()
            else {}
        )
        self.alerts = (
            {a["id"]: Alert(**a) for a in json.loads(self._al_path.read_text("utf-8"))}
            if self._al_path.exists()
            else {}
        )
        self._save()

    def _seed_json(self, name: str, default):
        path = self.seed / name
        return json.loads(path.read_text("utf-8")) if path.exists() else default

    def person(self, pid: str | None) -> dict:
        """Unknown or missing ids fall back to the first technician."""
        if pid and pid in self.people:
            return self.people[pid]
        return next((p for p in self.people.values() if p["role"] == "technician"),
                    {"id": "technician", "name": self.plant["technician"]["name"], "role": "technician"})

    def _save(self) -> None:
        for path, rows in ((self._kh_path, self.know_how.values()), (self._wo_path, self.work_orders.values()),
                           (self._al_path, self.alerts.values())):
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps([asdict(r) for r in rows], ensure_ascii=False, indent=1), "utf-8")
            tmp.replace(path)

    def log(self, kind: str, **data) -> None:
        with self._lock, self._ev_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": _now(), "kind": kind, **data}, ensure_ascii=False) + "\n")

    def events(self) -> list[dict]:
        if not self._ev_path.exists():
            return []
        return [json.loads(x) for x in self._ev_path.read_text("utf-8").splitlines() if x.strip()]

    # ---- know-how ----
    def senior_label(self) -> str:
        s = self.plant["senior"]
        return f"{s['name']}{s.get('honorific', '')}"

    def add_learning(self, *, asset_tag: str, text: str, quote: str, said_by: str, quote_score: float, pcm: bytes | None) -> KnowHow:
        with self._lock:
            k = KnowHow(id=f"K-{secrets.token_hex(3)}", asset_tag=asset_tag, text=text, quote=quote,
                        said_by=said_by, quote_score=quote_score)
            if pcm:
                self._write_clip(k, pcm)
            self.know_how[k.id] = k
            self._save()
        self.log("learning_captured", id=k.id)
        return k

    def _write_clip(self, k: KnowHow, pcm: bytes, rate: int = 16000, synthetic: bool = False) -> None:
        name = f"{k.id}-{secrets.token_hex(2)}.wav"
        (self.clips / name).write_bytes(pcm_to_wav(pcm, rate))
        k.clip, k.clip_seconds, k.synthetic_clip = name, round(len(pcm) / 2 / rate, 1), synthetic

    def set_clip(self, kid: str, pcm: bytes, rate: int, synthetic: bool = False) -> KnowHow:
        with self._lock:
            k = self.know_how[kid]
            self._write_clip(k, pcm, rate, synthetic)
            self._save()
        self.log("clip_recorded", id=kid, synthetic=synthetic)
        return k

    def decide(self, kid: str, approve: bool, text: str | None = None) -> KnowHow:
        """Only the senior's approval screen calls this. No tool can."""
        with self._lock:
            k = self.know_how[kid]
            if k.status != "pending":
                raise ValueError(f"{kid} is already {k.status}")
            if text and text.strip():
                k.text = text.strip()
            k.status = "approved" if approve else "rejected"
            k.approved_by = self.senior_label() if approve else ""
            k.decided_at = _now()
            self._save()
        self.log("learning_approved" if approve else "learning_rejected", id=kid)
        return k

    def approved(self) -> list[KnowHow]:
        return [k for k in self.know_how.values() if k.status == "approved"]

    # ---- work orders ----
    OPEN = ("draft", "pending_approval", "raised")

    def draft_order(self, **fields) -> WorkOrder:
        with self._lock:
            n = 1001 + len(self.work_orders)
            w = WorkOrder(id=f"W-{secrets.token_hex(3)}", key=f"{self.plant.get('work_order_prefix', 'WO')}-{n}",
                          status="draft", **fields)
            self.work_orders[w.id] = w
            self._save()
        self.log("work_order_drafted", id=w.id)
        return w

    def open_orders(self, asset_tag: str, exclude: str | None = None) -> list[WorkOrder]:
        return [w for w in self.work_orders.values()
                if w.asset_tag == asset_tag and w.status in ("pending_approval", "raised") and w.id != exclude]

    def set_order_status(self, wid: str, status: str, *, by: str = "", allowed_from: tuple = ()) -> WorkOrder:
        with self._lock:
            w = self.work_orders[wid]
            if allowed_from and w.status not in allowed_from:
                raise ValueError(f"work order {w.key} is {w.status}")
            w.status = status
            if status == "raised":
                w.raised_at = _now()
                if by:
                    w.approved_by = by
            elif status in ("cancelled", "rejected", "superseded"):
                w.closed_at = _now()
                if by and status == "rejected":
                    w.approved_by = by
            self._save()
        self.log(f"work_order_{status}", id=wid, key=w.key, by=by)
        return w

    def update_order(self, wid: str, **fields) -> WorkOrder:
        """Set fields on a work order (the Jira sync's bookkeeping) and save."""
        with self._lock:
            w = self.work_orders[wid]
            for k, v in fields.items():
                setattr(w, k, v)
            self._save()
        return w

    def raise_order(self, wid: str, by: str = "") -> WorkOrder:
        return self.set_order_status(wid, "raised", by=by, allowed_from=("draft", "pending_approval"))

    # ---- alerts ----
    def add_alert(self, kind: str, text: str, reported_by: str, asset_tag: str = "") -> Alert:
        with self._lock:
            a = Alert(id=f"A-{secrets.token_hex(3)}", kind=kind, text=text, reported_by=reported_by, asset_tag=asset_tag)
            self.alerts[a.id] = a
            self._save()
        self.log(f"alert_{kind}", id=a.id)
        return a

    def ack_alert(self, aid: str, by: str) -> Alert:
        with self._lock:
            a = self.alerts[aid]
            if a.status != "open":
                raise ValueError(f"alert {aid} is already {a.status}")
            a.status, a.acknowledged_by, a.acknowledged_at = "acknowledged", by, _now()
            self._save()
        self.log("alert_acknowledged", id=aid, by=by)
        return a

    # ---- numbers ----
    def metrics(self) -> dict:
        ev = self.events()
        kinds = [e["kind"] for e in ev]
        lat = sorted(e["ms"] for e in ev if e["kind"] == "latency")
        grounded = sorted(e["ms"] for e in ev if e["kind"] == "grounded_latency")
        usage = [e for e in ev if e["kind"] == "usage"]
        in_min = sum(e.get("in_s", 0) for e in usage) / 60
        out_min = sum(e.get("out_s", 0) for e in usage) / 60
        answered = kinds.count("answer_cited")

        def pct(p: float, xs=None):
            xs = lat if xs is None else xs
            return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None

        # Cost from Gemini's own token counts (the context is re-billed every turn), at the Cloud Billing catalog
        # prices for Gemini 3.8 Live read on 2026-12-01; the audio-minute estimate only when no token counts exist.
        tok: dict[str, int] = {}
        for e in usage:
            for k, v in (e.get("tokens") or {}).items():
                tok[k] = tok.get(k, 0) + v
        cost = sum(tok.get(k, 0) * p for k, p in TOKEN_PRICE_USD.items()) if tok else in_min * 0.005 + out_min * 0.018
        search = sorted(e["ms"] for e in ev if e["kind"] == "agent_search")
        return {
            "answers_cited": answered,
            "answers_uncited": kinds.count("answer_uncited"),
            "blocked_by_code": sum(k.endswith("_blocked") for k in kinds),
            "isolations_confirmed": kinds.count("isolation_confirmed"),
            "work_orders_raised": kinds.count("work_order_raised"),
            "learnings_captured": kinds.count("learning_captured"),
            "learnings_approved": kinds.count("learning_approved"),
            "latency_samples": len(lat),
            "latency_p50_ms": pct(0.5),
            "latency_p95_ms": pct(0.95),
            "grounded_samples": len(grounded),
            "grounded_p50_ms": pct(0.5, grounded),
            "grounded_p95_ms": pct(0.95, grounded),
            "duplicates_caught": kinds.count("duplicate_caught"),
            "corrections": kinds.count("work_order_superseded"),
            "cancellations": kinds.count("work_order_cancelled"),
            "approvals_routed": kinds.count("work_order_pending_approval"),
            "approved_by_supervisor": sum(1 for e in ev if e["kind"] == "work_order_raised" and e.get("by")),
            "danger_alerts": kinds.count("alert_danger"),
            "help_requests": kinds.count("alert_help"),
            "permission_blocks": kinds.count("permission_blocked"),
            "history_matches": kinds.count("history_searched"),
            "audio_in_min": round(in_min, 2),
            "audio_out_min": round(out_min, 2),
            "est_cost_usd": round(cost, 4),
            "est_cost_per_answer_usd": round(cost / answered, 4) if answered else None,
            "cost_from_tokens": bool(tok),
            "tokens": tok,
            "agent_search_samples": len(search),
            "agent_search_p50_ms": pct(0.5, search),
            "agent_search_p95_ms": pct(0.95, search),
            "search_fallbacks": kinds.count("search_fallback"),
            "approved_in_gemini_enterprise": kinds.count("approved_in_gemini_enterprise"),
        }


# USD per token, Gemini 3.8 Live (Vertex AI "Online Predictions" SKUs in the Cloud Billing catalog, read 2026-12-01).
TOKEN_PRICE_USD = {"in_text": 0.75e-6, "in_audio": 3.00e-6, "in_image": 1.00e-6, "in_video": 1.00e-6,
                   "out_text": 4.50e-6, "out_audio": 12.00e-6, "thoughts": 4.50e-6}


def load_sops(folder: Path) -> dict[str, dict]:
    """SOP markdown -> {id: {title, applies, steps: [{n, text, loto}]}}."""
    out = {}
    for path in sorted(folder.glob("*.md")):
        lines = path.read_text("utf-8").splitlines()
        head = lines[0].lstrip("# ").strip()
        sop_id, _, title = head.partition(" ")
        applies = next((x.split(":", 1)[1].strip() for x in lines if x.lower().startswith("applies to:")), "all")
        steps = []
        for line in lines:
            m = re.match(r"^(\d+)\.\s+(.*)$", line.strip())
            if m:
                text = m.group(2)
                steps.append({
                    "n": int(m.group(1)),
                    "text": re.sub(r"^\[(LOTO|ISOLATE)\]\s*", "", text),
                    "loto": text.startswith("[LOTO]"),  # only after confirmed isolation
                    "isolate": text.startswith("[ISOLATE]"),  # the isolation step itself
                })
        out[sop_id] = {"id": sop_id, "title": title, "applies": applies, "steps": steps}
    return out
