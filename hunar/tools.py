"""Tools for Gemini Live, each behind a code gate.

Know:  research (all of the below in one round trip), lookup_asset, search_sop, search_know_how, search_history, cite
Safe:  get_steps, confirm_isolation, escalate_to_senior (+ danger words detected in code)
Act:   check_spares, draft_work_order, confirm_work_order, cancel_work_order
Learn: capture_learning
No tool approves know-how or work orders: only the senior's and supervisor's screens do.
Role limits (roles.py) are checked here, not in the prompt.
"""

from __future__ import annotations

import asyncio
import logging
import time

from dataclasses import asdict
from typing import Any

from google.genai import types

from . import agent_search, gates, prompts, roles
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


class ToolBox:
    mode = "technician"
    proactive = False

    def __init__(self, store: Store, person: dict | None = None, jira=None, search=None):
        self.store = store
        self.jira = jira  # hunar/jira.py JiraSync, or None when Jira is not configured
        self.search = search  # hunar/agent_search.py AgentSearch over the SOP documents, or None (local word overlap)
        self.person = person or store.person(None)
        self.role = self.person.get("role", "technician")
        self.isolated: dict[str, str] = {}  # asset tag -> lock number, this session only
        self.drafts: dict[str, dict] = {}  # work order id -> {turn, readback_turn}
        self.danger_segments: set[int] = set()  # segments already alerted
        self.dup_warned: dict[str, int] = {}  # asset tag -> model turn when the duplicate warning was given
        self.step_asset: dict[str, str] = {}  # SOP step id -> the asset it was found for (for SOPs that apply to all)
        self.nudged = -1  # the question a stall nudge was last sent for (once per question)
        self.alert_ids: list[str] = []  # alerts raised in this session

    def declarations(self) -> list[types.FunctionDeclaration]:
        return TOOLS

    def system_instruction(self) -> str:
        return prompts.technician(self.store.plant, self.store.assets, self.person)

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
        return await fn(args, turn)

    def stalled(self, turn: Turn) -> bool:
        """The model said it would check, then ended its turn without calling a tool (seen live on a loud floor)."""
        text = turn.model_text.strip()
        if turn.exchange_tools or not text or "?" in text or len(text) > 90 or self.nudged == turn.question:
            return False
        return bool(gates.promised_to_check(text))

    def on_turn_complete(self, turn: Turn) -> list[dict]:
        events = []
        if self.stalled(turn):
            self.nudged = turn.question
            self.store.log("stall_nudged", text=turn.model_text)
            events.append({"t": "_nudge", "text": ("[CONTINUE] You told the technician you would check. Do it now: call research for "
                                                   "their question, cite, and answer. If you did not catch the question, ask them to repeat it.")})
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
            view["withheld"] = (f"Withheld until {asset or 'the equipment'} is isolated. Tell the technician to isolate at "
                                "the MCC, apply their personal lock, try-start to verify zero energy, and say their lock number.")
        return view

    def _known_ids(self) -> dict[str, dict]:
        ids = {}
        for sop in self.store.sops.values():
            for st in sop["steps"]:
                ids[f"{sop['id']}#{st['n']}"] = {"kind": "sop", "sop": sop, "step": st}
        for k in self.store.approved():
            ids[k.id] = {"kind": "know_how", "know_how": k}
        for h in self.store.history:
            ids[h["key"]] = {"kind": "history", "history": h}
        return ids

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
                    return hits, {"source": "agent_search", "ms": ms, "chunks": len(chunks), "docs": docs[:4]}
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
            else:
                cards.append({"kind": "know_how", **asdict(item["know_how"])})
        return {"ok": True, "cited": ids, "_grounded": True, "_events": [{"t": "citation", "cards": cards}]}

    async def _t_research(self, args, turn):
        """Fewer round trips = a faster grounded answer: asset + SOP + tips + history in one call."""
        if not str(args.get("asset_tag") or "").strip():
            # A general procedure (lock-out rules, emergencies): SOPs for all equipment, no machine history.
            sop = await self._t_search_sop({"query": args.get("query", "")}, turn)
            general = [x for x in sop["results"] if self.store.sops[x["id"].split("#")[0]]["applies"] == "all"]
            return {"ok": True, "asset": None, "sop_steps": (general or sop["results"])[:4], "_search": sop.get("_search"),
                    "approved_tips": [], "past_work_orders": [],
                    "next": "General procedure: call cite with the ids you use, then answer. For a specific machine, ask for its tag."}
        asset, err = self._asset(args.get("asset_tag"))
        if err:
            return err
        q = {"query": args.get("query", ""), "asset_tag": asset["tag"]}
        sop = await self._t_search_sop(q, turn)
        kh = await self._t_search_know_how(q, turn)
        hist = await self._t_search_history(q, turn)
        steps = sop["results"][:4]
        locked = [x["id"] for x in steps if x.get("requires_isolation")]
        extra = {}
        if locked:  # the hands-on answer is "isolate first": say so plainly, and show the isolation card on screen
            extra["isolation_required"] = {
                "steps": locked,
                "tell_technician": (f"These steps exist but are withheld until {asset['tag']} is isolated. Tell the technician to "
                                    "isolate it at the MCC, apply their personal lock and tag, try-start to verify zero energy, "
                                    "and say their lock number. This is the answer to a hands-on question: do not escalate for it.")}
            extra["_events"] = [{"t": "loto", "asset": asset["tag"], "state": "required"}]
        return {"ok": True, "asset": {**asset, "isolated_in_this_session": asset["tag"] in self.isolated}, **extra,
                "sop_steps": steps, "_search": sop.get("_search"), "approved_tips": kh["results"][:3],
                "past_work_orders": hist["past_work_orders"][:3], "open_work_orders": hist["open_work_orders"],
                "next": "Call cite with the ids you use, then answer."}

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
            result["withheld"] = (
                f"{withheld} step(s) need confirmed isolation of {asset['tag']}. Tell the technician to isolate at the MCC, "
                "apply their personal lock, try-start to verify zero energy, and say their lock number."
            )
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
        ok, reason = gates.confirms_isolation(lock, " . ".join(s.text for s in fresh), self.store.assets)
        if not ok:
            self.store.log("isolation_blocked", asset=asset["tag"], reason=reason)
            return {"ok": False, "error": reason}
        for s in fresh:
            s.confirmed_isolation = True
        digits = gates.digits_spoken(lock) or lock
        self.isolated[asset["tag"]] = digits
        self.store.log("isolation_confirmed", asset=asset["tag"], lock=digits)
        return {"ok": True, "asset": asset["tag"], "lock": digits, "note": "Isolation confirmed. Isolation steps are now available via get_steps.",
                "_events": [{"t": "loto", "asset": asset["tag"], "state": "isolated", "lock": digits}]}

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
