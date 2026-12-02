"""Tools for Gemini Live, each behind a code gate.

Know:  research (all of the below in one round trip), lookup_asset, search_sop, search_know_how, search_history, cite,
       search_manual (the makers' manuals, only when MANUAL_SEARCH_ENGINE is set)
Safe:  get_steps, confirm_isolation, escalate_to_senior (+ danger words detected in code)
Act:   check_spares, draft_work_order, confirm_work_order, cancel_work_order
Learn: capture_learning
No tool approves know-how or work orders: only the senior's and supervisor's screens do.
Role limits (roles.py) are checked here, not in the prompt.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time

from dataclasses import asdict
from typing import Any

from google.genai import types

from . import agent_search, gates, prompts, roles
from .manuals import HANDS_ON, applies as manual_applies, redact as redact_manual
from .websearch import WEB_HANDS_ON, WEB_MARKER, held_words
from .audio import trim_silence
from .store import Store
from .turn import Turn

log = logging.getLogger("hunar.tools")
S, O, A, B = "STRING", "OBJECT", "ARRAY", "BOOLEAN"


def _decl(name: str, desc: str, props: dict, required: list[str]) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(name=name, description=desc, parameters={"type": O, "properties": props, "required": required})


TAG = {"type": S, "description": "Equipment tag, e.g. P-101"}

TOOLS = [
    _decl("research", "One call for a work question: checks the asset tag and returns matching SOP steps, seniors' approved tips and past work orders together. Use this instead of the separate searches. For a general plant procedure with no machine (lock-out rules, emergencies), leave asset_tag empty.",
          {"asset_tag": {"type": S, "description": "Equipment tag, e.g. P-101; empty for a general procedure"},
           "query": {"type": S, "description": "English keywords for the problem, e.g. vibration after restart"}},
          ["query"]),
    _decl("lookup_asset", "Find the equipment in the asset register by its tag.", {"tag": TAG}, ["tag"]),
    _decl("search_sop", "Search the plant SOPs (English) for steps relevant to the problem.",
          {"query": {"type": S, "description": "English keywords, e.g. vibration coupling"}, "asset_tag": TAG}, ["query"]),
    _decl("search_know_how", "Search senior technicians' approved know-how (what is not written in the SOP).",
          {"query": {"type": S, "description": "English keywords"}, "asset_tag": TAG}, ["query"]),
    _decl("search_history", "Search past work orders for this equipment: what failed before, what was found, what fixed it. Also shows open orders.",
          {"asset_tag": TAG, "query": {"type": S, "description": "English keywords"}}, ["asset_tag"]),
    _decl("cite", "Cite the SOP steps, know-how and past work orders your answer relies on, before answering. Shows them on screen.",
          {"source_ids": {"type": A, "items": {"type": S}, "description": "ids returned by search_sop / search_know_how / search_history"}}, ["source_ids"]),
    _decl("check_spares", "Check store stock for a part.",
          {"query": {"type": S, "description": "Part name or code"}, "asset_tag": TAG}, ["query"]),
    _decl("get_steps", "Get procedure steps from an SOP. Steps that need isolation are withheld until confirm_isolation succeeds.",
          {"sop_id": {"type": S}, "asset_tag": TAG}, ["sop_id", "asset_tag"]),
    _decl("confirm_isolation", "Record that the technician isolated the equipment. Only after THEY said their lock number and that the try-start failed.",
          {"asset_tag": TAG, "lock_number": {"type": S, "description": "Digits of the technician's lock, as they said it"}},
          ["asset_tag", "lock_number"]),
    _decl("draft_work_order", "Draft a work order. Returns a readback you must read aloud before confirming.",
          {"asset_tag": TAG, "problem": {"type": S}, "action": {"type": S},
           "part_codes": {"type": A, "items": {"type": S}, "description": "Spare part codes from check_spares, may be empty"},
           "priority": {"type": S, "description": "low | medium | high"},
           "force_new": {"type": B, "description": "Only if the technician confirmed it is a different problem from an open order"}},
          ["asset_tag", "problem", "action"]),
    _decl("confirm_work_order", "Raise the drafted work order, after you read it back and the technician said yes.",
          {"work_order_id": {"type": S}}, ["work_order_id"]),
    _decl("cancel_work_order", "Cancel a work order from this conversation, only after the technician asked to cancel it.",
          {"work_order_id": {"type": S}}, ["work_order_id"]),
    _decl("escalate_to_senior", "Alert the senior (and supervisor): nothing approved answers the question, the technician asks for help, or it is unsafe.",
          {"reason": {"type": S}, "asset_tag": TAG, "urgency": {"type": S, "description": "normal | urgent"}}, ["reason"]),
    _decl("capture_learning", "Save something the technician found that is not in the SOP, for the senior to approve.",
          {"asset_tag": TAG, "finding": {"type": S, "description": "One English sentence: condition -> cause -> action"},
           "quote": {"type": S, "description": "The technician's exact words, not paraphrased"}},
          ["asset_tag", "finding", "quote"]),
]

# Tools that answer the question or close it. Searching alone doesn't: a short "checking..." after a search is a stall.
CLOSING_TOOLS = {"cite", "escalate_to_senior", "get_steps", "check_spares", "confirm_isolation", "draft_work_order",
                 "confirm_work_order", "cancel_work_order", "capture_learning"}

# Declared only when the makers' manuals are connected (MANUAL_SEARCH_ENGINE).
SEARCH_MANUAL = _decl(
    "search_manual",
    "Search the equipment makers' manuals (pumps, mechanical seals) and cement industry guides, for when research found "
    "nothing that answers. Returns short passages with the manual and page. They are general guidance for this type of "
    "equipment, not this plant's approved procedure and not this machine's own manual.",
    {"asset_tag": {"type": S, "description": "Equipment tag, e.g. P-101; empty for a plant-wide question"},
     "query": {"type": S, "description": "English keywords, e.g. minimum gland leakage drops per minute"}},
    ["query"])

# Declared only when the web search is on (WEB_SEARCH=1).
SEARCH_WEB = _decl(
    "search_web",
    "Last resort: search the open web with Google Search, only after research (and search_manual, if you have it) found "
    "nothing for this question. Returns a short unverified answer with the websites it came from. Hands-on advice is "
    "never returned.",
    {"asset_tag": {"type": S, "description": "Equipment tag, e.g. C-301; empty for a plant-wide question"},
     "query": {"type": S, "description": "English: the problem in a few words, e.g. screw compressor high discharge temperature"}},
    ["query"])


class ToolBox:
    mode = "technician"
    proactive = False

    def __init__(self, store: Store, person: dict | None = None, jira=None, search=None, manuals=None, web=None):
        self.store = store
        self.jira = jira  # hunar/jira.py JiraSync, or None when Jira is not configured
        self.search = search  # hunar/agent_search.py AgentSearch over the SOP documents, or None (local word overlap)
        self.manuals = manuals  # hunar/manuals.py ManualSearch over the makers' manuals, or None (no search_manual tool)
        self.manual_found: dict[str, dict] = {}  # passage id -> {entry, page, text, asset}, raw text kept here only
        self.web = web  # hunar/websearch.py WebSearch (Gemini Flash + Google Search), or None (no search_web tool)
        self.web_found: dict[str, dict] = {}  # WEB-n -> {text, sites, query}, raw text kept here only
        self.web_by_q: dict[int, dict] = {}  # question -> what the web search returned for it (never searched twice)
        self.searched: dict[int, set[str]] = {}  # question -> the tools that answered for it (search_web comes last)
        self.person = person or store.person(None)
        self.role = self.person.get("role", "technician")
        self.isolated: dict[str, str] = {}  # asset tag -> the lock (or permit, or key) number, this session only
        self.drafts: dict[str, dict] = {}  # work order id -> {turn, readback_turn}
        self.danger_segments: set[int] = set()  # segments already alerted
        self.dup_warned: dict[str, int] = {}  # asset tag -> model turn when the duplicate warning was given
        self.step_asset: dict[str, str] = {}  # SOP step id -> the asset it was found for (for SOPs that apply to all)
        self.nudged: tuple = ()  # (question, searches done) when a stall nudge was last sent: once per stage of a question
        self.alert_ids: list[str] = []  # alerts raised in this session
        # question -> {asset, say}: research found that the best answer to it is a withheld step, so it is "isolate first"
        self.isolation_asked: dict[int, dict] = {}
        self.isolation_reminded: int | None = None  # the question last reminded to say "isolate first" (once each)

    @property
    def isolation(self) -> dict:
        """How this plant shows a machine is isolated (plant.json "isolation", chosen at onboarding): lock, permit or key."""
        return gates.isolation_of(self.store.plant)

    @property
    def proof(self) -> str:
        """What the technician says to confirm it: "their lock number and that the try-start failed"."""
        return gates.proof_text(self.isolation)

    def declarations(self) -> list[types.FunctionDeclaration]:
        tools = [self._confirm_isolation_decl() if d.name == "confirm_isolation" else d for d in TOOLS]
        return [*tools, *([SEARCH_MANUAL] if self.manuals is not None else []), *([SEARCH_WEB] if self.web is not None else [])]

    def _confirm_isolation_decl(self) -> types.FunctionDeclaration:
        """confirm_isolation in this plant's words. The argument keeps its name; it holds a permit or key number too."""
        noun = gates.ISOLATION_METHODS[self.isolation["method"]]["noun"]
        return _decl("confirm_isolation", f"Record that the technician isolated the equipment. Only after THEY said {self.proof}.",
                     {"asset_tag": TAG, "lock_number": {"type": S, "description": f"Digits of the technician's {noun} number, as they said it"}},
                     ["asset_tag", "lock_number"])

    def system_instruction(self) -> str:
        return prompts.technician(self.store.plant, self.store.assets, self.person, manuals=self.manuals is not None,
                                  web=self.web is not None)

    def _blocked(self, reason: str, **log) -> dict:
        self.store.log("permission_blocked", role=self.role, reason=reason, **log)
        return {"ok": False, "permission": True, "error": reason,
                "_events": [{"t": "permission", "role": self.role, "text": reason}]}

    def on_heard(self, turn: Turn) -> list[dict]:
        """Runs on every transcript chunk. Danger words stop the job without waiting for the model."""
        seg = id(turn.open)
        if seg in self.danger_segments:
            return []
        hit = gates.danger_words(turn.open.text)
        if not hit:
            return []
        self.danger_segments.add(seg)
        a = self.store.add_alert("danger", f"{self.person['name']} said: \u201c{turn.open.text.strip()[:200]}\u201d",
                                 self.person["name"])
        self.alert_ids.append(a.id)
        return [
            {"t": "danger", "word": hit, "alert": asdict(a)},
            {"t": "_say", "text": (f"[SAFETY] The technician just said \"{hit}\". In their language, tell them right now to stop the "
                                   "machine if it is safe to do so, step back, and wait. Say the senior and the supervisor have been "
                                   "alerted. Do not give any repair step until they say it is safe.")},
        ]

    async def handle(self, name: str, args: dict[str, Any], turn: Turn) -> dict:
        fn = getattr(self, f"_t_{name}", None)
        if fn is None:
            return {"ok": False, "error": f"unknown tool {name}"}
        question = turn.question
        result = await fn(args, turn)
        if result.get("ok") is not False:
            self.searched.setdefault(question, set()).add(name)
        return result

    def stalled(self, turn: Turn) -> bool:
        """The model said it would check, then ended its turn without answering: before any tool (seen live on a loud
        floor), or after searching with nothing cited or escalated yet (seen live after search_manual)."""
        text = turn.model_text.strip()
        if "?" in text or len(text) > 90 or self.nudged == self._stage(turn):
            return False
        if CLOSING_TOOLS.intersection(turn.exchange_tools):
            return False
        if not text:  # a silent end: a stall only once it searched (a tool-only turn is often followed by speech)
            return bool(self.searched.get(turn.question, set()) & {"research", "search_sop"})
        return bool(gates.promised_to_check(text))

    def after_tools(self, turn: Turn) -> str | None:
        """Called once the tool results went back to Gemini. If Hunar searched for this question but has neither answered
        nor escalated, this is what to tell it should it then go quiet (seen live: research, search_manual, silence)."""
        done = self.searched.get(turn.question, set())
        if not done & {"research", "search_sop"} or CLOSING_TOOLS.intersection(turn.exchange_tools):
            return None
        if self.nudged == self._stage(turn):
            return None
        return self._carry_on(turn)

    def still_open(self, turn: Turn, key: tuple) -> bool:
        """The question is where it was when the nudge was planned: no new search, no answer, no escalation."""
        return self._stage(turn) == key and not CLOSING_TOOLS.intersection(turn.exchange_tools)

    def nudge_due(self, key: tuple) -> bool:
        """The bridge asks just before it sends a nudge: once per stage of a question, however many were scheduled."""
        if key == self.nudged:
            return False
        self.nudged = key
        self.store.log("stall_nudged", stage=list(key[1]))
        return True

    def _stage(self, turn: Turn) -> tuple:
        """How far this question got: a stall after a new search may be nudged again, the same stall twice may not."""
        return turn.question, tuple(sorted(self.searched.get(turn.question, ())))

    def _public(self, text: str) -> str:
        """What may go to Google: no asset tag of this plant, no person's or the plant's name. Other codes (E47) stay."""
        for tag in self.store.assets:
            m = re.match(r"([A-Za-z]+)-0*(\d+)$", tag)
            if m:
                text = re.sub(rf"(?<![A-Za-z]){m.group(1)}[\s\-_]*0*{m.group(2)}(?!\d)", " ", text, flags=re.I)
        plant = self.store.plant
        names = [p.get("name", "") for p in self.store.people.values()] + [plant.get("plant", ""), plant["senior"]["name"],
                                                                          plant.get("technician", {}).get("name", "")]
        for name in sorted({n for n in names if len(n) > 2}, key=len, reverse=True):
            text = re.sub(re.escape(name), " ", text, flags=re.I)
        return " ".join(text.replace(" ,", ",").split()).strip(" ,:-")

    def _skipped_isolation(self, turn: Turn) -> bool:
        """Research said this question's answer is "isolate first", Hunar has spoken, and it never mentioned isolating."""
        asked = self.isolation_asked.get(turn.question)
        return bool(asked and asked["asset"] not in self.isolated and turn.model_text.strip()
                    and self.isolation_reminded != turn.question and not gates.mentions_isolation(turn.model_text))

    def _carry_on(self, turn: Turn) -> str:
        """What a stalled model should do next for this question."""
        done = self.searched.get(turn.question, set())
        asked = self.isolation_asked.get(turn.question)
        if asked and asked["asset"] not in self.isolated:
            return ("[CONTINUE] You said you would check, then stopped. Carry on now, without repeating yourself: say what "
                    "you found that they can check without touching the machine, if anything, then that the hands-on part "
                    f"needs {asked['asset']} isolated first: \"{asked['say']}\" Then ask them to say {self.proof}.")
        if not done & {"research", "search_sop"}:
            return ("[CONTINUE] You told the technician you would check. Do it now: call research for their question, cite, "
                    "and answer. If you did not catch the question, ask them to repeat it.")
        nxt = ("search_manual" if self.manuals is not None and "search_manual" not in done else
               "search_web" if self.web is not None and "search_web" not in done else None)
        then = f"call {nxt}" if nxt else f"call escalate_to_senior and tell them {self.store.senior_label()} has been alerted"
        return ("[CONTINUE] You said you would check, then stopped. Carry on now, without repeating yourself: if what you "
                f"found answers the question, call cite and answer; if not, {then}.")

    def on_turn_complete(self, turn: Turn) -> list[dict]:
        events = []
        if self.stalled(turn):
            self.store.log("stall_seen", text=turn.model_text)
            # after a search the model has clearly stopped: nudge sooner than before any tool (tuned live at 2.5 s)
            searched = bool(self.searched.get(turn.question, set()) & {"research", "search_sop"})
            quick = searched and turn.model_text.strip()  # it said "checking" after searching: clearly stopped
            events.append({"t": "_nudge", "text": self._carry_on(turn), "key": self._stage(turn),
                           **({"after": 1.0} if quick else {})})
        elif self._skipped_isolation(turn):
            # It answered a hands-on question with the free steps only, or escalated, and never said to isolate
            # (seen live: "watch the belt from the walkway" for checking idler rolls on a running belt).
            self.isolation_reminded = turn.question
            asked = self.isolation_asked[turn.question]
            self.store.log("isolation_reminded", asset=asked["asset"], text=turn.model_text)
            events.append({"t": "_nudge", "after": 0.5, "text": (
                f"[CONTINUE] What they asked needs {asked['asset']} isolated first, and you haven't said so. Without "
                f"repeating your answer, tell them now: \"{asked['say']}\" Then ask them to say {self.proof}.")})
        # Did the model just read a pending work order back aloud?
        for wid, d in self.drafts.items():
            w = self.store.work_orders[wid]
            if w.status == "draft" and d["readback_turn"] is None and turn.model_turns >= d["turn"]:
                if gates.read_back_spoken(turn.model_text, w.asset_tag):
                    d["readback_turn"] = turn.model_turns
        if gates.is_uncited_answer(turn.model_text, turn.exchange_tools):
            self.store.log("answer_uncited", text=turn.model_text)
            events.append({"t": "uncited", "text": turn.model_text})
        return events

    # ---- helpers ----
    def _asset(self, raw: str) -> tuple[dict | None, dict | None]:
        asset, near = gates.find_asset(str(raw or ""), self.store.assets)
        if asset:
            return asset, None
        self.store.log("asset_blocked", tag=raw)
        return None, {"ok": False, "error": f"no asset '{raw}' in the register; ask the technician to repeat the tag", "known_tags": near}

    @staticmethod
    def _step_asset(sop: dict, tag: str = "") -> str:
        """The asset an SOP step is about: the SOP's own asset, else the one it was looked up for."""
        return sop["applies"] if sop["applies"] != "all" else (tag or "")

    def _step_view(self, sop: dict, st: dict, asset: str) -> dict:
        """An SOP step as the model and the screen may see it. A step that needs isolation keeps its id
        (so it can be cited) but not its text, until that asset is isolated in this session."""
        locked = bool(st["loto"]) and asset not in self.isolated
        view = {"id": f"{sop['id']}#{st['n']}", "sop": sop["title"], "step": st["n"],
                "requires_isolation": locked, "text": None if locked else st["text"]}
        if locked:
            iso = next((f"{sop['id']}#{s['n']}" for s in sop["steps"] if s["isolate"]), None)
            how = f"as the plant's isolation step {iso} says" if iso else "as the plant's lock-out procedure says"
            view["withheld"] = (f"Withheld until {asset or 'the equipment'} is isolated. Tell the technician to isolate it "
                                f"first, {how}, then to say {self.proof}.")
        return view

    def _isolate_how(self, sop: dict, tag: str, turn: Turn) -> list[dict]:
        """The plant's own isolation step(s) for this machine: from this SOP, else from another SOP for the same machine.
        They are never withheld (you need them to isolate), and they are offered so the model can cite them."""
        for cand in [sop, *(s for s in self.store.sops.values() if s is not sop and s["applies"] == tag)]:
            steps = [st for st in cand["steps"] if st["isolate"]]
            if steps:
                views = [self._step_view(cand, st, tag) for st in steps[:2]]
                for v in views:
                    turn.offer(v["id"])
                    self.step_asset[v["id"]] = tag
                return views
        return []

    def _known_ids(self) -> dict[str, dict]:
        ids = {}
        for sop in self.store.sops.values():
            for st in sop["steps"]:
                ids[f"{sop['id']}#{st['n']}"] = {"kind": "sop", "sop": sop, "step": st}
        for k in self.store.approved():
            ids[k.id] = {"kind": "know_how", "know_how": k}
        for h in self.store.history:
            ids[h["key"]] = {"kind": "history", "history": h}
        for pid in self.manual_found:
            ids[pid] = {"kind": "manual"}
        for wid in self.web_found:
            ids[wid] = {"kind": "web"}
        return ids

    def _web_view(self, wid: str) -> dict:
        """A web answer as the model and the screen may see it: hands-on advice always withheld, isolated or not."""
        w = self.web_found[wid]
        text, withheld = redact_manual(w["text"], WEB_HANDS_ON, WEB_MARKER)
        view = {"id": wid, "source": "the web (Google Search), unverified", "text": text, "sites": w["sites"][:5]}
        if withheld:
            view["withheld"] = f"{withheld} hands-on sentence(s) from the web withheld. Hands-on steps never come from the web."
        return view

    def _manual_view(self, pid: str) -> dict:
        """A manual passage as the model and the screen may see it: hands-on sentences withheld until the asset it was
        found for is isolated in this session (with no asset named, always withheld)."""
        p = self.manual_found[pid]
        isolated = bool(p["asset"]) and p["asset"] in self.isolated
        text, withheld = (p["text"], 0) if isolated else redact_manual(p["text"])
        view = {"id": pid, "manual": p["entry"]["title"], "kind": p["entry"]["kind"], "page": p["page"],
                "requires_isolation": withheld > 0, "text": text}
        if p["entry"].get("year"):
            view["year"] = p["entry"]["year"]
        if withheld:
            view["withheld"] = (f"{withheld} hands-on sentence(s) withheld until {p['asset'] or 'the equipment'} is isolated. "
                                "Tell the technician to isolate it first, as the plant's isolation step for it says, then to "
                                f"say {self.proof}.")
        return view

    # ---- tools ----
    async def _t_lookup_asset(self, args, turn):
        asset, err = self._asset(args.get("tag"))
        if err:
            return err
        return {"ok": True, **asset, "isolated_in_this_session": asset["tag"] in self.isolated}

    async def _sop_hits(self, q: str, tag: str) -> tuple[list[tuple[dict, dict]], dict]:
        """Best SOP steps for this question: Agent Search when it is on, else (or if it fails) local word overlap."""
        meta: dict = {"source": "local"}
        if self.search is not None:
            asset = self.store.assets.get(tag)
            t0 = time.perf_counter()
            try:
                query = f"{asset['name']} ({asset['type']}): {q}" if asset else q
                chunks = await self.search.chunks(query)
                ms = round((time.perf_counter() - t0) * 1000)
                hits = agent_search.rank_steps(chunks, self.store.sops, tag, q)
                self.store.log("agent_search", ms=ms, query=q, asset=tag, chunks=len(chunks), steps=len(hits))
                if hits:
                    docs = list(dict.fromkeys(c["sop_id"] for c in chunks if c.get("sop_id") in self.store.sops))
                    # for the screen only (the bridge keeps _search away from the model): lock-out text masked
                    shown = agent_search.preview(chunks[:5], self.store.sops,
                                                 unlocked=lambda sop: self._step_asset(sop, tag) in self.isolated)
                    return hits, {"source": "agent_search", "ms": ms, "chunks": len(chunks), "docs": docs[:4],
                                  "query": query, "previews": shown}
                meta = {"source": "local", "agent_search_ms": ms, "fallback": "no matching steps"}
            except Exception as e:  # slow or down: never stall a voice turn on the index
                ms = round((time.perf_counter() - t0) * 1000)
                log.warning("agent search failed after %d ms: %s", ms, e)
                self.store.log("search_fallback", ms=ms, error=type(e).__name__)
                meta = {"source": "local", "agent_search_ms": ms, "fallback": type(e).__name__}
        scored = []
        for sop in self.store.sops.values():
            if tag and sop["applies"] not in ("all", tag):
                continue
            for st in sop["steps"]:
                score = gates.overlap(q, f"{sop['title']} {st['text']}") + (0.3 if sop["applies"] == tag else 0)
                scored.append((score, sop, st))
        scored.sort(key=lambda h: -h[0])
        return [(sop, st) for score, sop, st in scored[:6] if score > 0], meta

    async def _t_search_sop(self, args, turn):
        q = str(args.get("query", ""))
        tag = gates.canonical_tag(str(args.get("asset_tag", ""))) or ""
        hits, meta = await self._sop_hits(q, tag)
        out = []
        for sop, st in hits:
            asset = self._step_asset(sop, tag)
            view = self._step_view(sop, st, asset)
            turn.offer(view["id"])
            self.step_asset[view["id"]] = asset
            out.append(view)
        return {"ok": True, "results": out, "_search": meta}

    async def _t_search_know_how(self, args, turn):
        q = str(args.get("query", ""))
        tag = gates.canonical_tag(str(args.get("asset_tag", ""))) or ""
        rows = [k for k in self.store.approved() if not tag or k.asset_tag == tag]
        rows.sort(key=lambda k: -gates.overlap(q, f"{k.text} {k.quote}"))
        for k in rows[:4]:
            turn.offer(k.id)
        return {"ok": True, "results": [
            {"id": k.id, "asset_tag": k.asset_tag, "text": k.text, "said_by": k.said_by, "approved_by": k.approved_by,
             "has_recording": bool(k.clip)} for k in rows[:4]
        ], "note": "Only approved know-how is listed."}

    async def _t_cite(self, args, turn):
        ids = [str(i) for i in (args.get("source_ids") or [])]
        known = self._known_ids()
        ok, reason = gates.check_sources(ids, set(known), turn.offered_now(), earlier=set(turn.offered))
        if not ok:
            self.store.log("cite_blocked", ids=ids, reason=reason)
            return {"ok": False, "error": reason}
        self.store.log("answer_cited", ids=ids)
        cards = []
        for i in ids:
            item = known[i]
            if item["kind"] == "sop":
                sop = item["sop"]
                view = self._step_view(sop, item["step"], self._step_asset(sop, self.step_asset.get(i, "")))
                cards.append({"kind": "sop", "id": i, "title": sop["title"], "step": view["step"],
                              "text": view["text"], "requires_isolation": view["requires_isolation"]})
            elif item["kind"] == "history":
                cards.append({"kind": "history", **item["history"]})
            elif item["kind"] == "web":
                view = self._web_view(i)
                cards.append({"kind": "web", "id": i, "text": view["text"], "sites": view["sites"]})
            elif item["kind"] == "manual":
                view = self._manual_view(i)
                cards.append({"kind": "manual", "id": i, "title": view["manual"], "page": view["page"], "year": view.get("year"),
                              "text": view["text"], "requires_isolation": view["requires_isolation"]})
            else:
                cards.append({"kind": "know_how", **asdict(item["know_how"])})
        result = {"ok": True, "cited": ids, "_grounded": True, "_events": [{"t": "citation", "cards": cards}]}
        outside = [i for i in ids if known[i]["kind"] in ("manual", "web")]
        if outside:  # not approved for this plant: the senior hears about it, in code, whatever the model does next
            result.update(self._alert_outside(outside, known, turn))
            result["_events"] += result.pop("_alert_events", [])
        return result

    def _alert_outside(self, ids: list[str], known: dict, turn: Turn) -> dict:
        """Hunar answered from a maker's manual or the web: alert the senior once (an open help alert counts)."""
        senior = self.store.senior_label()
        recent = [self.store.alerts[i] for i in self.alert_ids if i in self.store.alerts]
        if any(a.status == "open" and a.kind == "help" and time.time() - a.created_at < 120 for a in recent):
            return {"senior": f"{senior} has already been alerted"}
        web = [i for i in ids if known[i]["kind"] == "web"]
        tags = [self.manual_found[i]["asset"] for i in ids if i in self.manual_found] + \
               [self.web_found[i].get("asset", "") for i in web if i in self.web_found]
        tag = next((x for x in tags if x), "")
        asked = " ".join(next((s.text for s in reversed(turn.segments()) if s.text.strip()), "").split())[:160]
        what = "the web (unverified, via Google Search)" if web else "a maker's manual"
        text = (f"{self.person['name']}{f' asked: “{asked}”.' if asked else ' asked a question.'} No SOP or approved tip "
                f"answers it, so Hunar answered from {what}: {', '.join(ids)}. Please confirm or correct it for this plant.")
        a = self.store.add_alert("help", text, self.person["name"], tag)
        self.alert_ids.append(a.id)
        self.store.log("outside_answer_alerted", ids=ids, alert=a.id)
        return {"senior": f"{senior} has been alerted to check it: tell the technician",
                "_alert_events": [{"t": "escalated", "alert": asdict(a), "by": "code"}]}

    async def _t_research(self, args, turn):
        """Fewer round trips = a faster grounded answer: asset + SOP + tips + history in one call."""
        if not str(args.get("asset_tag") or "").strip():
            # A general procedure (lock-out rules, emergencies): SOPs for all equipment, no machine history.
            sop = await self._t_search_sop({"query": args.get("query", "")}, turn)
            general = [x for x in sop["results"] if self.store.sops[x["id"].split("#")[0]]["applies"] == "all"]
            return {"ok": True, "asset": None, "sop_steps": (general or sop["results"])[:4], "_search": sop.get("_search"),
                    "approved_tips": [], "past_work_orders": [],
                    "next": "General procedure: call cite with the ids you use, then answer. For a specific machine, ask for its tag."
                            + self._manual_hint()}
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        q = {"query": args.get("query", ""), "asset_tag": asset["tag"]}
        sop = await self._t_search_sop(q, turn)
        kh = await self._t_search_know_how(q, turn)
        hist = await self._t_search_history(q, turn)
        steps = sop["results"][:4]
        extra, nxt = {}, "Call cite with the ids you use, then answer." + self._manual_hint()
        # The step that best matches the question is withheld: what they asked is hands-on work, and the answer is
        # "isolate first". A withheld step lower down is only part of the same SOP (a reading question about a pump
        # whose SOP ends in lock-out work), so it stays marked on the step and nothing more (seen: 21 of 37 questions).
        if self._about_withheld(str(args.get("query", "")), steps, asset):
            tag = asset["tag"]
            how = self._isolate_how(self.store.sops[steps[0]["id"].split("#")[0]], tag, turn)
            say = " ".join(h["text"] for h in how) or f"Isolate {tag} as the plant's lock-out procedure says."
            cite = f" (cite {', '.join(h['id'] for h in how)})" if how else ""
            self.isolation_asked[turn.question] = {"asset": tag, "say": say}
            # "Isolate first" is added to the answer, not put in its place: a step they can do from outside, an approved
            # tip or a past work order may still say where to look (seen live, Q07: "belt runs left at the tail pulley,
            # what do I check?" got only "isolate first", and lost the senior's tip that answers it).
            extra["isolation_required"] = {
                "steps": [x["id"] for x in steps if x.get("requires_isolation")],
                "isolate_first": how,
                "tell_technician": (f"The hands-on part of what they asked needs {tag} isolated first: those steps exist "
                                    "but are withheld until then. First say anything here that answers their question "
                                    "without touching the machine (a step done from outside, an approved tip, a past work "
                                    f"order). Then tell them the hands-on part needs isolating first, with the plant's "
                                    f"isolation step{cite}: \"{say}\" Then ask them to say {self.proof}. Do not say the "
                                    "procedure is missing, and do not escalate for it.")}
            extra["_events"] = [{"t": "loto", "asset": tag, "state": "required", "how": say}]
            nxt = ("Cite what you use, the isolation step included. Answer what you can from outside the machine first, then "
                   f"say the hands-on part needs isolating first, then ask them to say {self.proof}. Don't escalate and "
                   "don't search further for this.")
        return {"ok": True, **extra, "asset": {**asset, "isolated_in_this_session": asset["tag"] in self.isolated},
                "sop_steps": steps, "_search": sop.get("_search"), "approved_tips": kh["results"][:3],
                "past_work_orders": hist["past_work_orders"][:3], "open_work_orders": hist["open_work_orders"],
                "next": nxt}

    def _about_withheld(self, query: str, steps: list[dict], asset: dict) -> bool:
        """The question is about a withheld step: it ranks first, and its own words match the question better than any
        free step does (a tie is a reading question: "bearing temperature" also matches a lock-out step that checks the
        bearing housings). The machine's own name doesn't count ("belt" matches every step of a belt conveyor's SOPs:
        seen live, "belt drifting" ranked the torn-belt SOP first and got "isolate first" instead of the answer). With
        no words in common, nothing says the question is about that step, so the answer isn't replaced."""
        if not steps or not steps[0].get("requires_isolation"):
            return False
        own = set(re.findall(r"[a-z0-9]+", f"{asset.get('name', '')} {asset.get('type', '')}".lower()))
        q = " ".join(w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in own)

        def words(view: dict) -> float:
            sop_id, n = view["id"].split("#")
            text = next(st["text"] for st in self.store.sops[sop_id]["steps"] if str(st["n"]) == n)
            return gates.overlap(q, text)

        top, free = words(steps[0]), max((words(v) for v in steps if not v.get("requires_isolation")), default=0.0)
        return top > free

    def _manual_hint(self) -> str:
        nxt = "search_manual" if self.manuals is not None else "search_web" if self.web is not None else ""
        return f" If none of these answers the question, call {nxt} before escalating." if nxt else ""

    def _first(self, turn, name: str) -> dict | None:
        """search_manual and search_web are fallbacks: the plant's own sources come first, for this same question."""
        done = self.searched.get(turn.question, set())
        if not done & {"research", "search_sop"}:
            self.store.log("fallback_blocked", tool=name, reason="no research for this question")
            return {"ok": False, "error": f"search the plant's own sources first: call research for this question, then {name} only if nothing answers"}
        if name == "search_web" and self.manuals is not None and "search_manual" not in done:
            self.store.log("fallback_blocked", tool=name, reason="no search_manual for this question")
            return {"ok": False, "error": "check the makers' manuals first: call search_manual for this question, then search_web only if nothing answers"}
        return None

    async def _t_search_manual(self, args, turn):
        """The makers' manuals, for when the plant's own sources have no answer. Only catalogued manuals for this type
        of equipment come back, and hands-on sentences are withheld until the asset is isolated."""
        if self.manuals is None:
            return {"ok": False, "error": "the makers' manuals are not connected; escalate_to_senior if nothing else answers"}
        blocked = self._first(turn, "search_manual")
        if blocked:
            return blocked
        asset = None
        if str(args.get("asset_tag") or "").strip():
            asset, err = self._asset(args.get("asset_tag"))
            if err:
                return err
        q = str(args.get("query", ""))
        query = f"{asset['name']} ({asset['type']}): {q}" if asset else q
        # The web search starts alongside: if no maker's manual covers this equipment, its answer is ready one model
        # round trip sooner (and one stall fewer). If a manual does, the web call is dropped.
        web_query = self._web_query(asset, q)
        web_task = (asyncio.ensure_future(self.web.answer(web_query))
                    if self.web is not None and turn.question not in self.web_by_q else None)
        t0 = time.perf_counter()
        try:
            found = await self.manuals.passages(query)
        except Exception as e:  # slow or down: say so, never stall the voice turn
            if web_task:
                web_task.cancel()
            ms = round((time.perf_counter() - t0) * 1000)
            log.warning("manual search failed after %d ms: %s", ms, e)
            self.store.log("manual_search_failed", ms=ms, error=type(e).__name__)
            return {"ok": False, "error": "the makers' manuals did not answer in time; call escalate_to_senior",
                    "_search": {"source": "manual_search", "ms": ms, "fallback": type(e).__name__}}
        ms = round((time.perf_counter() - t0) * 1000)
        tag = asset["tag"] if asset else ""
        kept: dict[str, dict] = {}  # passage id -> passage, best first, at most 4
        skipped = set()
        for f in found:
            entry = self.store.manuals.get(f["doc"])
            if entry is None or not manual_applies(entry, asset):  # not catalogued, or a manual for other equipment
                skipped.add(f["doc"])
                continue
            pid = f"{entry['id']}-p{f['page'] or '0'}"
            if pid in kept:
                kept[pid]["text"] += " " + f["text"]  # a second answer from the same page
            elif len(kept) < 4:
                kept[pid] = {"entry": entry, "page": f["page"], "text": f["text"], "asset": tag}
        self.manual_found.update(kept)
        views = []
        for pid in kept:
            turn.offer(pid)
            views.append(self._manual_view(pid))
        withheld = [v["id"] for v in views if v["requires_isolation"]]
        words = held_words(" ".join(kept[i]["text"] for i in withheld), HANDS_ON)
        self.store.log("manual_search", ms=ms, query=q, asset=tag, passages=len(found), kept=[v["id"] for v in views],
                       skipped=sorted(skipped), withheld=withheld)
        meta = {"source": "manual_search", "ms": ms, "query": query, "skipped": len(skipped),
                "docs": list(dict.fromkeys(v["id"].rsplit("-p", 1)[0] for v in views)), "withheld_words": words}
        web_next = " If none answers, call search_web now." if self.web is not None else ""
        if not views:
            if web_task is None:
                return {"ok": True, "results": [], "_search": meta,
                        "note": "No maker's manual covers this. Don't guess: call escalate_to_senior."}
            web = await self._web_finish(web_task, web_query, turn, time.perf_counter(), tag=tag)
            meta["web"] = web.pop("_search", None)
            self.searched.setdefault(turn.question, set()).add("search_web")
            return {"ok": True, "results": [], "web_results": web.get("results", []), "_search": meta,
                    "note": "No maker's manual covers this, so the web was searched as well. " + (web.get("note") or web.get("error", ""))}
        if web_task:
            web_task.cancel()
        out = {"ok": True, "results": views, "_search": meta,
               "note": ("Makers' general manuals for this type of equipment: not this plant's approved procedure and not this "
                        "machine's own manual. Use a passage only if it answers the question. Say which manual and page, cite "
                        "the ids you use (citing them alerts the senior to confirm it for this plant: tell the technician). "
                        "If an SOP or approved tip says something different, follow the plant." + web_next)}
        if withheld and asset:
            out["_events"] = [{"t": "loto", "asset": tag, "state": "required"}]
        return out

    async def _t_search_web(self, args, turn):
        """The last resort, after the plant's sources and the manuals: Google Search through Gemini Flash. Only sentences
        grounded in a web page come back, hands-on advice never does, and the model is told to escalate as well."""
        if self.web is None:
            return {"ok": False, "error": "web search is not connected; escalate_to_senior if nothing else answers"}
        blocked = self._first(turn, "search_web")
        if blocked:
            return blocked
        asset = None
        if str(args.get("asset_tag") or "").strip():
            asset, err = self._asset(args.get("asset_tag"))
            if err:
                return err
        if turn.question in self.web_by_q:  # already searched for this question: the same answer, no second search
            again = dict(self.web_by_q[turn.question])
            again["_search"] = {**(again.get("_search") or {}), "cached": True, "ms": 0}
            again["note"] = "Already searched the web for this question; this is what it found. " + again.get("note", "")
            return again
        query = self._web_query(asset, str(args.get("query", "")))
        return await self._web_finish(asyncio.ensure_future(self.web.answer(query)), query, turn, time.perf_counter(),
                                      tag=asset["tag"] if asset else "")

    def _web_query(self, asset: dict | None, q: str) -> str:
        """Only the kind of equipment and the problem go to Google: never the plant, a tag or a person."""
        q = self._public(q)
        return f"{asset['type']}: {q}" if asset else q

    async def _web_finish(self, task, query: str, turn, t0: float, tag: str = "") -> dict:
        """Wait for a web search and turn it into what the model and the screen may see."""
        try:
            found = await task
        except Exception as e:  # slow or down: say so, never stall the voice turn
            ms = round((time.perf_counter() - t0) * 1000)
            log.warning("web search failed after %d ms: %s", ms, e)
            self.store.log("web_search_failed", ms=ms, error=type(e).__name__)
            return {"ok": False, "error": "the web search did not answer in time; call escalate_to_senior",
                    "_search": {"source": "web", "ms": ms, "query": query, "fallback": type(e).__name__}}
        ms = round((time.perf_counter() - t0) * 1000)
        domains = list(dict.fromkeys(s["domain"] for s in found["sites"] if s["domain"]))
        meta = {"source": "web", "ms": ms, "query": query, "queries": found["queries"], "sites": found["sites"][:8],
                "rendered": found.get("rendered")}
        senior = self.store.senior_label()
        if not found["text"] or "no clear answer" in found["text"].lower():
            self.store.log("web_search", ms=ms, query=query, sites=len(domains), kept=0)
            out = {"ok": True, "results": [], "_search": meta,
                   "note": "The web had no clear, sourced answer. Don't guess: call escalate_to_senior."}
        else:
            wid = f"WEB-{len(self.web_found) + 1}"
            self.web_found[wid] = {"text": found["text"], "sites": domains, "query": query, "asset": tag}
            turn.offer(wid)
            view = self._web_view(wid)
            meta["withheld"] = view["text"] is None or "withheld" in view
            meta["withheld_words"] = held_words(found["text"], WEB_HANDS_ON)
            self.store.log("web_search", ms=ms, query=query, sites=len(domains), kept=1, id=wid,
                           withheld=bool(view.get("withheld")), withheld_by=meta["withheld_words"])
            if view["text"] is None:
                out = {"ok": True, "results": [view], "_search": meta,
                       "note": f"What the web says is all hands-on work, which never comes from the web. Call escalate_to_senior so {senior} can help."}
            else:
                out = {"ok": True, "results": [view], "_search": meta,
                       "note": (f"Unverified text from the open web: not this plant's procedure and not a maker's manual. Use "
                                f"it only if it answers the question, and only for likely causes or normal readings. Say it is "
                                f"from the web and not checked for this plant, and cite {wid}: citing it alerts {senior} to "
                                "check it, so tell the technician. Never give hands-on steps from the web.")}
        self.web_by_q[turn.question] = dict(out)
        return out

    async def _t_search_history(self, args, turn):
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        q = str(args.get("query", ""))
        past = [h for h in self.store.history if h["asset_tag"] == asset["tag"]]
        past.sort(key=lambda h: h["date"], reverse=True)  # newest first, then best match
        past.sort(key=lambda h: -gates.overlap(q, f"{h['problem']} {h['finding']} {h['action']}"))
        for h in past[:4]:
            turn.offer(h["key"])
        open_now = [{"key": w.key, "problem": w.problem, "status": w.status} for w in self.store.open_orders(asset["tag"])]
        self.store.log("history_searched", asset=asset["tag"], hits=len(past))
        return {"ok": True, "past_work_orders": past[:4], "open_work_orders": open_now,
                "note": "Past orders are evidence of what failed before; cite their keys when you use them."}

    async def _t_check_spares(self, args, turn):
        q = str(args.get("query", ""))
        tag = gates.canonical_tag(str(args.get("asset_tag", ""))) or ""
        scored = sorted(self.store.spares, key=lambda p: -(gates.overlap(q, f"{p['code']} {p['part']}") + (0.2 if tag in p["fits"] else 0)))
        hits = [p for p in scored[:3] if gates.overlap(q, f"{p['code']} {p['part']}") > 0]
        self.store.log("spares_checked", query=q)
        return {"ok": True, "results": hits or [], "note": "" if hits else "No matching part in the store list."}

    async def _t_get_steps(self, args, turn):
        sop = self.store.sops.get(str(args.get("sop_id", "")).split("#")[0])
        if not sop:
            return {"ok": False, "error": "unknown sop_id", "known": list(self.store.sops)}
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        if sop["applies"] not in ("all", asset["tag"]):
            self.store.log("steps_blocked", asset=asset["tag"], sop=sop["id"], reason="sop for another asset")
            return {"ok": False, "error": f"{sop['id']} is for {sop['applies']}, not {asset['tag']}; use the SOP for this asset"}
        isolated = asset["tag"] in self.isolated
        steps, withheld = [], 0
        for st in sop["steps"]:
            if st["loto"] and not isolated:
                withheld += 1
                continue
            sid = f"{sop['id']}#{st['n']}"
            turn.offer(sid)
            self.step_asset[sid] = asset["tag"]
            steps.append({"id": sid, "n": st["n"], "text": st["text"], "isolation_step": st["isolate"]})
        result = {"ok": True, "sop": sop["title"], "steps": steps}
        if withheld:
            self.store.log("steps_blocked", asset=asset["tag"], withheld=withheld)
            iso = [s["n"] for s in steps if s["isolation_step"]]
            how = f"isolate it as step {', '.join(map(str, iso))} says" if iso else "isolate it as the plant's lock-out procedure says"
            result["withheld"] = (f"{withheld} step(s) need confirmed isolation of {asset['tag']}. Tell the technician to "
                                  f"{how}, then to say {self.proof}.")
            result["_events"] = [{"t": "loto", "asset": asset["tag"], "state": "required"}]
        return result

    async def _t_confirm_isolation(self, args, turn):
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        allowed, why = roles.can_isolate(self.role, asset)
        if not allowed:
            return self._blocked(why, asset=asset["tag"])
        lock = str(args.get("lock_number", ""))
        # Only the technician's last two utterances count, and words that already confirmed one lock-out don't count again.
        recent = [s for s in turn.segments() if s.text.strip()][-2:]
        fresh = [s for s in recent if not s.confirmed_isolation]
        ok, reason = gates.confirms_isolation(lock, " . ".join(s.text for s in fresh), self.store.assets, self.isolation)
        if not ok:
            self.store.log("isolation_blocked", asset=asset["tag"], reason=reason)
            return {"ok": False, "error": reason}
        for s in fresh:
            s.confirmed_isolation = True
        digits = gates.digits_spoken(lock) or lock
        self.isolated[asset["tag"]] = digits
        self.store.log("isolation_confirmed", asset=asset["tag"], lock=digits)
        noun = gates.ISOLATION_METHODS[self.isolation["method"]]["noun"]
        return {"ok": True, "asset": asset["tag"], "lock": digits, "proof": noun,
                "note": "Isolation confirmed. Isolation steps are now available via get_steps.",
                "_events": [{"t": "loto", "asset": asset["tag"], "state": "isolated", "lock": digits, "proof": noun}]}

    async def _t_draft_work_order(self, args, turn):
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        codes = [str(c).upper() for c in (args.get("part_codes") or [])]
        by_code = {p["code"]: p for p in self.store.spares}
        unknown = [c for c in codes if c not in by_code]
        if unknown:
            self.store.log("work_order_blocked", reason="unknown parts", parts=unknown)
            return {"ok": False, "error": f"unknown part codes {unknown}; use check_spares first"}
        parts = [{"code": c, "part": by_code[c]["part"], "in_stock": by_code[c]["qty"]} for c in codes]
        prio = str(args.get("priority", "medium")).lower()
        prio = prio if prio in ("low", "medium", "high") else "medium"
        problem, action = str(args.get("problem", "")).strip(), str(args.get("action", "")).strip()
        if len(problem) < 4 or len(action) < 4:
            return {"ok": False, "error": "problem and action are required"}
        dup = [w for w in self.store.open_orders(asset["tag"])]
        # force_new counts only if the technician was told about the open order and answered since.
        warned = self.dup_warned.get(asset["tag"])
        force_ok = bool(args.get("force_new")) and warned is not None and gates.normalize(turn.heard_after(warned))
        if dup and not force_ok:
            self.dup_warned[asset["tag"]] = turn.model_turns
            d0 = dup[0]
            self.store.log("duplicate_caught", asset=asset["tag"], existing=d0.key)
            return {"ok": False, "duplicate_of": d0.key, "existing_problem": d0.problem, "existing_status": d0.status,
                    "error": (f"{d0.key} is already {d0.status.replace('_', ' ')} for {asset['tag']} ({d0.problem}). Tell the technician. "
                              "Only if they say it is a different problem, call draft_work_order again with force_new=true."),
                    "_events": [{"t": "duplicate", "key": d0.key, "asset": asset["tag"], "problem": d0.problem}]}
        # A new draft for the same machine replaces the old one: that is a spoken correction.
        superseded = []
        for old_id in list(self.drafts):
            old = self.store.work_orders[old_id]
            if old.status == "draft" and old.asset_tag == asset["tag"]:
                superseded.append(asdict(self.store.set_order_status(old_id, "superseded")))
        parts_txt = ", ".join(f"{p['code']}" for p in parts) or "no parts"
        readback = f"Work order for {asset['tag']}: {problem}. Action: {action}. Parts: {parts_txt}. Priority {prio}. Shall I raise it?"
        w = self.store.draft_order(asset_tag=asset["tag"], problem=problem, action=action, parts=parts, priority=prio,
                                   readback=readback, isolation_lock=self.isolated.get(asset["tag"]),
                                   requested_by=self.person["name"], requested_role=self.role)
        self.drafts[w.id] = {"turn": turn.model_turns, "readback_turn": None}
        route, why = roles.order_route(self.role, asset, prio)
        events = [{"t": "work_order", "order": o} for o in superseded] + [{"t": "work_order", "order": asdict(w)}]
        result = {"ok": True, "work_order_id": w.id, "readback": readback,
                  "instruction": "Read this back aloud in the technician's language, including the asset tag, then wait for their yes.",
                  "_events": events}
        if superseded:
            result["replaced"] = [o["key"] for o in superseded]
        if route == "supervisor":
            result["after_yes"] = f"It will go to the shift supervisor for approval: {why}. Say so in the read-back."
        return result

    async def _t_confirm_work_order(self, args, turn):
        wid = str(args.get("work_order_id", ""))
        w = self.store.work_orders.get(wid)
        d = self.drafts.get(wid)
        if not w or not d:
            return {"ok": False, "error": "no such draft in this conversation"}
        if w.status != "draft":
            return {"ok": False, "error": f"{w.key} is already {w.status}"}
        if d["readback_turn"] is None:
            self.store.log("work_order_blocked", id=wid, reason="no read-back")
            return {"ok": False, "error": f"read the work order back aloud first, including {w.asset_tag}, then ask for a yes"}
        reply = turn.heard_after(d["readback_turn"])
        if not gates.is_yes(reply):
            self.store.log("work_order_blocked", id=wid, reason="no yes", heard=reply)
            return {"ok": False, "error": "the technician has not said yes after the read-back; ask again"}
        route, why = roles.order_route(self.role, self.store.assets[w.asset_tag], w.priority)
        if route == "supervisor":
            with self.store._lock:
                w.approval_reason = why
            w = self.store.set_order_status(wid, "pending_approval", allowed_from=("draft",))
            sup = self.store.plant.get("supervisor", {}).get("name", "the supervisor")
            return {"ok": True, "key": w.key, "status": "pending_approval",
                    "note": f"Sent to {sup} for approval ({why}). Tell the technician it is waiting for approval.",
                    "_events": [{"t": "work_order", "order": asdict(w)}]}
        w = self.store.raise_order(wid)
        result = {"ok": True, "key": w.key, "status": "raised"}
        if self.jira:
            # Wait briefly so Hunar can say the real Jira number; if Jira is slow the sync finishes in the background.
            try:
                w = await asyncio.wait_for(asyncio.to_thread(self.jira.sync, wid), timeout=5)
            except asyncio.TimeoutError:
                w = self.store.work_orders[wid]
            result["key"] = w.key
            result["jira"] = w.jira_key or "pending"
            result["note"] = (f"Created in Jira as {w.jira_key}. Tell the technician the number." if w.jira_key else
                              "Raised in Hunar. Jira has not answered yet; it will be sent again automatically.")
        result["_events"] = [{"t": "work_order", "order": asdict(w)}]
        return result

    async def _t_cancel_work_order(self, args, turn):
        ref = str(args.get("work_order_id", ""))
        w = self.store.work_orders.get(ref) or next((x for x in self.store.work_orders.values() if ref in (x.key, x.local_key)), None)
        if not w or w.id not in self.drafts:
            return {"ok": False, "error": "only work orders from this conversation can be cancelled by voice"}
        if w.status not in ("draft", "pending_approval", "raised"):
            return {"ok": False, "error": f"{w.key} is already {w.status}"}
        if not gates.says_cancel(turn.open.text):
            self.store.log("cancel_blocked", id=w.id)
            return {"ok": False, "error": "the technician has not asked to cancel in their own words; confirm with them first"}
        w = self.store.set_order_status(w.id, "cancelled")
        if self.jira and w.jira_key:
            self.jira.sync_soon(w.id)  # comment on the Jira issue and move it to Done
        return {"ok": True, "key": w.key, "status": "cancelled", "_events": [{"t": "work_order", "order": asdict(w)}]}

    async def _t_escalate_to_senior(self, args, turn):
        reason = str(args.get("reason", "")).strip()
        if len(reason) < 4:
            return {"ok": False, "error": "say why you are escalating"}
        tag = gates.canonical_tag(str(args.get("asset_tag", ""))) or ""
        urgent = str(args.get("urgency", "normal")).lower() == "urgent"
        # Research found the answer is a withheld step: it exists, so paging the senior that "there is no procedure"
        # is wrong on both ends (seen live: "procedure not found", alert sent, no word about isolating). Urgent always goes.
        asked = self.isolation_asked.get(turn.question)
        if asked and not urgent and asked["asset"] not in self.isolated and tag in ("", asked["asset"]):
            self.store.log("escalation_blocked", reason="isolation_required", asset=asked["asset"])
            return {"ok": False, "error": (
                f"Not escalated: the procedure exists, and its hands-on steps are withheld until {asked['asset']} is "
                f"isolated. Tell the technician what they can check without touching the machine, if anything, then "
                f"to isolate first: \"{asked['say']}\" Then ask them to say {self.proof}. Don't say it wasn't found.")}
        result = self._escalate(reason, tag, urgent)
        # Escalated before looking anything up: if it was a question about doing a job (seen live: "how do I open the
        # strainer cover without stopping the pump?" paged as urgent), the answer is still in research.
        # Not when the code heard danger words in this question: that is an emergency, not a question about a job.
        if (tag in self.store.assets and id(turn.open) not in self.danger_segments
                and not self.searched.get(turn.question, set()) & {"research", "search_sop"}):
            result["next"] = (f"If they asked how to do a job on {tag} and nobody is hurt, call research for it now and "
                              "answer from what it returns: work on a running machine means isolate first. If someone is "
                              "hurt or in danger, keep them safe instead.")
        return result

    def _escalate(self, reason: str, tag: str, urgent: bool) -> dict:
        # The code may already have raised this alert in this session (danger words): don't page people twice.
        recent = [self.store.alerts[i] for i in self.alert_ids if i in self.store.alerts]
        recent = [x for x in recent if x.status == "open" and x.kind == ("danger" if urgent else "help")
                  and time.time() - x.created_at < 120]
        if recent:
            res = {"ok": True, "alert": recent[0].id, "status": f"{self.store.senior_label()} has already been alerted"}
            if urgent:  # but the screen still shows the stop
                res["_events"] = [{"t": "danger", "word": None, "by": "model", "alert": asdict(recent[0])}]
            return res
        a = self.store.add_alert("danger" if urgent else "help", reason, self.person["name"], tag if tag in self.store.assets else "")
        self.alert_ids.append(a.id)
        events = [{"t": "escalated", "alert": asdict(a)}]
        if urgent:  # the model heard danger the word list missed (a misheard "shock"): same stop banner on screen
            self.store.log("danger_by_model", id=a.id)
            events.insert(0, {"t": "danger", "word": None, "by": "model", "alert": asdict(a)})
        return {"ok": True, "alert": a.id, "status": f"{self.store.senior_label()} has been alerted", "_events": events}

    async def _t_capture_learning(self, args, turn):
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        quote, finding = str(args.get("quote", "")), str(args.get("finding", "")).strip()
        ok, reason, score = gates.check_quote(quote, turn.heard_recent())
        if not ok or len(finding) < 10:
            self.store.log("learning_blocked", reason=reason if not ok else "finding too short")
            return {"ok": False, "error": reason if not ok else "finding must be one full sentence"}
        best, best_score = None, 0.0
        for seg in turn.segments():
            s = gates.quote_score(quote, seg.text)
            if s >= best_score and seg.text:
                best, best_score = seg, s
        pcm = trim_silence(bytes(best.pcm)) if best else b""
        tech = self.person["name"]
        k = self.store.add_learning(asset_tag=asset["tag"], text=finding, quote=quote.strip(), said_by=tech,
                                    quote_score=round(score, 2), pcm=pcm or None)
        return {"ok": True, "id": k.id, "status": f"pending approval by {self.store.senior_label()}",
                "_events": [{"t": "learning", "know_how": asdict(k)}]}
