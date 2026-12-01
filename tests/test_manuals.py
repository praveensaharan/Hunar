"""The makers' manuals: only catalogued manuals for this type of equipment, hands-on sentences withheld until the asset
is isolated, passages citable like any other source, and a slow index never stalls the turn."""

import json

import pytest
from fastapi.testclient import TestClient

from hunar import manuals, prompts
from hunar.app import create
from hunar.config import ROOT, load_settings
from hunar.store import Store
from hunar.tools import ToolBox

from .fakes import FakeClient, call, heard, said
from .test_flow import until

# Real extractive answers from the reference index (scripts/sync_reference.py), as Agent Search returned them.
GLAND = ("If hot liquids are being pumped it may be necessary to slacken the gland nuts to achieve leakage. The pump should "
         "be run for 30 minutes with steady leakage and the gland nuts tightened by 10 degrees at a time until leakage is "
         "reduced to an acceptable level, normally a minimum of 120 drops per minute.")
LEAKAGE = "There must always be a small leakage; normally a minimum of 120 drops per minute."
AIR = ("Check suction pipe is airtight. Air leaks into pump through mechanical seal, sleeve joints, casing joint or pipe "
       "plugs. Check and replace faulty parts.")
SUCTION = ("Inlet of suction pipe insufficiently submerged. Check cut out system design. Total head of system higher than "
           "differential head of pump.")
INSULATION = "Insulation resistance must be at least 10 MΩ."
CATALOG = manuals.load_catalog(ROOT / "seed" / "manuals.json")
ASSETS = {a["tag"]: a for a in json.loads((ROOT / "seed" / "assets.json").read_text("utf-8"))}


def p(doc: str, page: str, text: str) -> dict:
    return {"doc": doc, "page": page, "text": text}


class FakeManuals:
    engine = "fake-manuals"

    def __init__(self, passages=None, fail: Exception | None = None):
        self.result, self.fail = passages or [], fail
        self.queries: list[str] = []

    async def passages(self, query: str, page_size: int = 5):
        self.queries.append(query)
        if self.fail:
            raise self.fail
        return [dict(x) for x in self.result]


@pytest.fixture
def make_env(tmp_path):
    def _make(manual_client):
        fake = FakeClient()
        app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                     manual_client=manual_client)
        return TestClient(app), fake, app.state.store
    return _make


def tool_msg(ws, fake, name, cid, **args):
    fake.session.push(call(name, call_id=cid, **args))
    while True:
        m = ws.receive_json()
        if m["t"] == "tool" and m["name"] == name:
            return m


def research_first(ws, fake, cid="r0", **args):
    """The plant's own sources come first: manuals and the web are fallbacks for the same question."""
    return tool_msg(ws, fake, "research", cid, query=args.get("query", "x"), **({"asset_tag": args["asset_tag"]} if "asset_tag" in args else {}))


# ---------- the hands-on gate ----------
def test_hands_on_sentences_are_withheld():
    assert manuals.redact(GLAND) == (None, 2)  # slacken / tighten the gland nuts
    text, n = manuals.redact(AIR)
    assert n == 1 and "replace" not in text and text.startswith("Check suction pipe is airtight. Air leaks into pump")
    assert text.endswith("[hands-on step withheld until isolated]")
    assert manuals.redact("Maximum reliability is obtained by near perfect alignment of 0.05 mm.") == (None, 1)


def test_readings_and_causes_pass():
    assert manuals.redact(SUCTION) == (SUCTION, 0)
    assert manuals.redact(LEAKAGE) == (LEAKAGE, 0)
    assert manuals.redact(INSULATION) == (INSULATION, 0)
    # "fitted with" describes the pump; it is not an instruction to fit something
    assert manuals.redact("If the pump is fitted with a packed gland there must be some leakage.")[1] == 0


def test_answer_markup_is_cleaned():
    assert manuals.clean("normally <b>120 drops per min</b> &amp; steady") == "normally 120 drops per min & steady"
    assert manuals.clean("**Likely causes:** moisture ingress") == "Likely causes: moisture ingress"
    assert manuals.clean("* Normal readings: 5 MΩ") == "Normal readings: 5 MΩ"


# ---------- which manuals apply ----------
def test_only_manuals_for_this_type_of_equipment_apply():
    pump, conveyor = ASSETS["P-101"], ASSETS["CV-204"]
    assert manuals.applies(CATALOG["puiom00079593_en_a4"], pump)  # horizontal centrifugal pump manual
    assert not manuals.applies(CATALOG["puiom85392711_en_a4"], pump)  # a submersible unit is not P-101
    assert manuals.applies(CATALOG["ssiomfis144_en_a5"], pump)  # mechanical seals go on pumps
    assert not manuals.applies(CATALOG["puiom00079593_en_a4"], conveyor)
    assert manuals.applies(CATALOG["CementBenchmarking14_May_25"], conveyor)  # plant-wide guide
    assert manuals.applies(CATALOG["puiom85392711_en_a4"], None)  # no asset named: any manual
    assert "GER-3620-P" not in CATALOG and "BEE_energy_conservation_cement" not in CATALOG  # off-domain, left out


# ---------- in the tools ----------
def test_search_manual_filters_redacts_and_cites(make_env):
    search = FakeManuals([p("puiom00079593_en_a4", "18", GLAND), p("puiom00079593_en_a4", "18", LEAKAGE),
                          p("puiom85392711_en_a4", "53", INSULATION), p("GER-3620-P", "43", "HGP interval is 24000 hours."),
                          p("puiom71569247_en_ltr", "27", AIR)])
    client, fake, store = make_env(search)
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 gland se kitna leakage theek hai?"))
        research_first(ws, fake, "rm1", asset_tag="P-101", query="minimum gland leakage")
        m = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-101", query="minimum gland leakage")
        r = m["result"]
        assert m["search"]["source"] == "manual_search" and "_search" not in r
        assert "Cooling water pump P-101" in search.queries[0]
        ids = [x["id"] for x in r["results"]]
        assert ids == ["MAN-PHL-p18", "MAN-UB-p27"]  # two answers on one page merge; BJ (submersible) and GER dropped
        phl = r["results"][0]
        assert phl["requires_isolation"] and "120 drops per minute" in phl["text"] and "withheld" in phl
        dumped = json.dumps(r)
        assert "slacken" not in dumped and "tightened" not in dumped and "replace faulty" not in dumped
        assert "escalate_to_senior" in r["note"] and "not this plant's approved procedure" in r["note"]
        fake.session.push(call("cite", call_id="c1", source_ids=["MAN-PHL-p18"]))
        cit, _ = until(ws, "citation")
        card = cit["cards"][0]
        assert card["kind"] == "manual" and card["page"] == "18" and card["title"].startswith("Flowserve PHL")
        assert "slacken" not in card["text"] and card["requires_isolation"]
    ev = [e for e in store.events() if e["kind"] == "manual_search"][0]
    assert ev["skipped"] == ["GER-3620-P", "puiom85392711_en_a4"] and ev["withheld"] == ["MAN-PHL-p18", "MAN-UB-p27"]


def test_isolation_releases_the_hands_on_text(make_env):
    client, fake, _ = make_env(FakeManuals([p("puiom00079593_en_a4", "18", GLAND)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        research_first(ws, fake, "rm1", asset_tag="P-101", query="gland nuts")
        r = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-101", query="gland nuts")["result"]
        assert r["results"][0]["text"] is None and r["results"][0]["requires_isolation"]
        fake.session.push(heard("Lock 47 laga diya, try start nahi chala."))
        assert tool_msg(ws, fake, "confirm_isolation", "i1", asset_tag="P-101", lock_number="47")["result"]["ok"]
        research_first(ws, fake, "rm2", asset_tag="P-101", query="gland nuts")
        r = tool_msg(ws, fake, "search_manual", "m2", asset_tag="P-101", query="gland nuts")["result"]
        assert r["results"][0]["text"] == GLAND and not r["results"][0]["requires_isolation"]


def test_no_asset_named_keeps_hands_on_text_withheld(make_env):
    client, fake, _ = make_env(FakeManuals([p("puiom71569247_en_ltr", "27", AIR)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        research_first(ws, fake, "rm1", query="air leak suction")
        r = tool_msg(ws, fake, "search_manual", "m1", query="air leak suction")["result"]
        assert r["results"][0]["requires_isolation"] and "replace" not in r["results"][0]["text"]


def test_no_manual_for_this_equipment_means_escalate(make_env):
    client, fake, _ = make_env(FakeManuals([p("puiom00079593_en_a4", "21", LEAKAGE)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        research_first(ws, fake, "rm1", asset_tag="CV-204", query="drive motor grease quantity")
        r = tool_msg(ws, fake, "search_manual", "m1", asset_tag="CV-204", query="drive motor grease quantity")["result"]
        assert r["ok"] and r["results"] == [] and "escalate_to_senior" in r["note"]
        # an id that was never returned can't be cited
        c = tool_msg(ws, fake, "cite", "c1", source_ids=["MAN-PHL-p21"])["result"]
        assert c["ok"] is False


def test_unknown_tag_is_refused(make_env):
    client, fake, _ = make_env(FakeManuals([p("puiom00079593_en_a4", "21", LEAKAGE)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        research_first(ws, fake, "rm1", asset_tag="P-101", query="leakage")
        r = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-109", query="leakage")["result"]
        assert r["ok"] is False and "P-109" in r["error"]


def test_slow_manual_search_tells_the_model_to_escalate(make_env):
    client, fake, store = make_env(FakeManuals(fail=TimeoutError("slow")))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        research_first(ws, fake, "rm1", asset_tag="P-101", query="leakage")
        m = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-101", query="leakage")
        assert m["result"]["ok"] is False and "escalate_to_senior" in m["result"]["error"]
        assert m["search"]["fallback"] == "TimeoutError"
    assert any(e["kind"] == "manual_search_failed" for e in store.events())


def test_research_points_to_the_manuals_only_when_connected(make_env, tmp_path):
    client, fake, _ = make_env(FakeManuals())
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool_msg(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")["result"]
        assert "search_manual" in r["next"]
    off = ToolBox(Store(tmp_path / "off", ROOT / "seed"))
    assert "search_manual" not in [d.name for d in off.declarations()]
    assert "search_manual" not in off.system_instruction()
    on = ToolBox(Store(tmp_path / "on", ROOT / "seed"), manuals=FakeManuals())
    assert "search_manual" in [d.name for d in on.declarations()] and "search_manual" in on.system_instruction()


def test_prompt_without_manuals_is_unchanged(tmp_path):
    store = Store(tmp_path, ROOT / "seed")
    text = prompts.technician(store.plant, store.assets)
    assert "manual" not in text.lower() and "step 6" not in text


def test_health_reports_manual_search(make_env):
    client, _, _ = make_env(FakeManuals())
    with client:
        assert client.get("/api/health").json()["manual_search"] == {"enabled": True, "engine": "fake-manuals"}


def test_manuals_come_after_the_plants_own_sources(make_env):
    client, fake, store = make_env(FakeManuals([p("puiom00079593_en_a4", "21", LEAKAGE)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-101", query="leakage")["result"]
        assert r["ok"] is False and "call research" in r["error"]
        research_first(ws, fake, "r1", asset_tag="P-101", query="leakage")
        assert tool_msg(ws, fake, "search_manual", "m2", asset_tag="P-101", query="leakage")["result"]["ok"]
        # a new question (after Hunar answered) needs its own research before the manuals again
        fake.session.push(*said("Manual kehta hai kam se kam 120 drops per minute."))
        until(ws, "turn_end")
        fake.session.push(heard("Aur ek baat, motor kitni garam honi chahiye?"))
        r = tool_msg(ws, fake, "search_manual", "m3", asset_tag="P-101", query="motor temperature")["result"]
        assert r["ok"] is False
    assert any(e["kind"] == "fallback_blocked" for e in store.events())
