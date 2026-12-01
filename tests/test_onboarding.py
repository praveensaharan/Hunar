"""Onboarding a new plant: reading its SOPs (PDF, Word, Markdown) and suggesting lock-out marks, its equipment list,
its people, a Jira project of its own (against a fake Jira), the readiness checks, and the live plant running at
/p/<plant>/ on the same gates as the sample plant."""

import io
import json
import re
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from hunar import onboarding as ob
from hunar.app import create
from hunar.config import ROOT, load_settings
from hunar.store import load_sops

from .fakes import FakeClient
from .test_flow import until
from .test_improvements import tool
from .test_jira import FakeJira, order

SEED_ASSETS = {a["tag"]: a for a in json.loads((ROOT / "seed" / "assets.json").read_text("utf-8"))}
SEED_SOPS = load_sops(ROOT / "seed" / "sops")


# ---------------------------------------------------------------- files built in the test, no fixtures on disk

def tiny_pdf(lines: list[str]) -> bytes:
    """A one-page PDF with these lines in Helvetica: what a plant's own exported SOP looks like to the parser."""
    esc = [x.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for x in lines]
    stream = "BT /F1 10 Tf 40 800 Td 13 TL " + " ".join(f"({x}) Tj T*" for x in esc) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def tiny_docx(paragraphs: list[tuple[str, str]]) -> bytes:
    """A Word file: (kind, text) with kind "h" (heading), "p" (paragraph) or "li" (an item of Word's numbered list,
    whose number is not in the text)."""
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = ""
    for kind, text in paragraphs:
        ppr = {"h": '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>',
               "li": '<w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr></w:pPr>'}.get(kind, "")
        body += f"<w:p>{ppr}<w:r><w:t xml:space=\"preserve\">{text}</w:t></w:r></w:p>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document {w}><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def tiny_xlsx(rows: list[list[str]]) -> bytes:
    """An Excel sheet with shared strings, the way Excel saves text."""
    strings, xml_rows = [], ""
    for r, row in enumerate(rows, start=1):
        cells = ""
        for c, val in enumerate(row):
            strings.append(val)
            cells += f'<c r="{chr(65 + c)}{r}" t="s"><v>{len(strings) - 1}</v></c>'
        xml_rows += f'<row r="{r}">{cells}</row>'
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{xml_rows}</sheetData></worksheet>')
    return buf.getvalue()


# ---------------------------------------------------------------- reading SOPs

def marks(sop):
    return [("I" if st["isolate"] else "L" if st["loto"] else "-") for st in sop["steps"]]


@pytest.mark.parametrize("sop_id", sorted(SEED_SOPS))
def test_suggested_marks_match_the_sample_plants_own(sop_id):
    """Strip the [ISOLATE]/[LOTO] marks from every sample SOP: Hunar's suggestion puts each one back."""
    raw = (ROOT / "seed" / "sops" / f"{sop_id}.md").read_text("utf-8")
    sop = ob.parse_sop(re.sub(r"\[(LOTO|ISOLATE)\]\s*", "", raw), f"{sop_id}.md", SEED_ASSETS)
    want = SEED_SOPS[sop_id]
    assert (sop["id"], sop["title"], sop["applies"]) == (want["id"], want["title"], want["applies"])
    assert [st["text"] for st in sop["steps"]] == [st["text"] for st in want["steps"]]
    assert marks(sop) == marks(want)
    assert sop["marks"] == ("suggested" if any(m != "-" for m in marks(want)) else "none")


def test_marks_in_the_document_are_kept_and_the_seed_format_round_trips(tmp_path):
    raw = (ROOT / "seed" / "sops" / "SOP-P101-03.md").read_text("utf-8")
    sop = ob.parse_sop(raw, "SOP-P101-03.md", SEED_ASSETS)
    assert sop["marks"] == "document" and marks(sop) == marks(SEED_SOPS["SOP-P101-03"])
    (tmp_path / "SOP-P101-03.md").write_text(ob.render_sop(sop), "utf-8")
    assert load_sops(tmp_path)["SOP-P101-03"] == SEED_SOPS["SOP-P101-03"]


def test_the_lockout_procedure_itself_is_never_withheld():
    raw = (ROOT / "seed" / "sops" / "SOP-GEN-LOTO-01.md").read_text("utf-8")
    sop = ob.parse_sop(raw, "loto.md", SEED_ASSETS)
    assert sop["applies"] == "all" and set(marks(sop)) == {"-"} and sop["marks"] == "none"


PLANT_SOP = """ACME CEMENT LTD - KOTPUTLI WORKS
STANDARD OPERATING PROCEDURE
Doc No: MECH/SOP/017      Rev: 02      Date: 12.03.2025
Title: Replacement of bag filter bags - Bag filter BF-201
1. Purpose
To describe the safe method for replacing damaged filter bags.
2. Scope
Applicable to the raw mill bag filter.
3. Responsibility
Mechanical maintenance engineer and shift in-charge.
4. Procedure
4.1 Take a work permit from the shift in-charge and inform the CCR operator before starting the
job.
4.2 Stop the ID fan and the bag filter from CCR, and wait until the outlet reads below 60 deg C. The
limit is
0.05 mm/s of vibration on the fan before you open anything.
4.3 Isolate the ID fan and the rotary airlock at the MCC, apply your personal lock and danger
tag, and try-start from the local station.
4.4 Open the inspection door and remove the damaged bag and cage from the tube sheet.
4.5 Fit the new bag and cage and check the snap band sits fully in the tube sheet hole.
4.6 Close the inspection door, remove your lock and hand back the permit.
5. Records
Work permit, bag replacement log.
"""


def test_a_plants_own_sop_layout_sections_subnumbers_and_wrapped_lines():
    sop = ob.parse_sop(PLANT_SOP, "bag filter.txt", {"BF-201": {"tag": "BF-201"}})
    assert sop["id"] == "MECH-SOP-017" and sop["title"] == "Replacement of bag filter bags - Bag filter BF-201"
    assert sop["applies"] == "BF-201"
    assert len(sop["steps"]) == 6  # not Purpose, Scope, Responsibility, Records, nor the wrapped "0.05 mm/s"
    assert sop["steps"][0]["text"].endswith("before starting the job.")
    assert "0.05 mm/s of vibration" in sop["steps"][1]["text"]
    assert marks(sop) == ["-", "-", "I", "L", "L", "-"]


def test_a_pdf_sop_is_read():
    pdf = tiny_pdf(["SOP-FAN-07 ID fan ID-301: high vibration", "Applies to: ID-301", "Steps",
                    "1. Read the vibration at both bearings with the handheld meter.",
                    "2. Isolate ID-301 at MCC panel 2, apply your personal lock and try-start.",
                    "3. Check the impeller for dust build-up and clean it with a scraper.",
                    "4. Remove your lock and restart the fan."])
    text, pages = ob.extract_text("fan.pdf", pdf)
    sop = ob.parse_sop(text, "fan.pdf", {"ID-301": {"tag": "ID-301"}})
    assert pages == 1 and sop["id"] == "SOP-FAN-07" and sop["applies"] == "ID-301"
    assert marks(sop) == ["-", "I", "L", "-"]


def test_a_word_sop_gets_its_automatic_numbering_back():
    docx = tiny_docx([("h", "WI-CV-03 Belt conveyor CV-110 belt cleaner replacement"), ("p", "Applies to: CV-110"),
                      ("h", "Procedure"), ("li", "Inform the CCR and stop the conveyor from the local station."),
                      ("li", "Isolate CV-110 at the MCC, apply your personal lock and tag, verify zero energy."),
                      ("li", "Remove the worn cleaner blade and fit the new blade."),
                      ("li", "Remove your lock and run the belt empty for two minutes.")])
    text, _ = ob.extract_text("cleaner.docx", docx)
    sop = ob.parse_sop(text, "cleaner.docx", {"CV-110": {"tag": "CV-110"}})
    assert sop["id"] == "WI-CV-03" and sop["applies"] == "CV-110" and len(sop["steps"]) == 4
    assert marks(sop) == ["-", "I", "L", "-"]


def test_hands_on_steps_without_an_isolation_step_are_flagged():
    sop = ob.parse_sop("# Gearbox oil change\n\n1. Drain the old oil into a tray.\n2. Replace the breather and refill the "
                       "gearbox to the mark.\n", "gb.md", {})
    assert set(marks(sop)) == {"-"}
    assert any("no step isolates the machine" in c for c in ob.sop_checks(sop))


# ---------------------------------------------------------------- the equipment list and the people

def test_tags_must_be_ones_hunar_can_hear():
    rows = ob.clean_assets([{"tag": "p101", "name": "Cooling pump", "type": "Centrifugal pump"}])
    assert rows[0]["tag"] == "P-101" and rows[0]["criticality"] == "B" and rows[0]["state"] == "running"
    with pytest.raises(ob.Invalid) as e:
        ob.clean_assets([{"tag": "PUMP-A-12X", "name": "x", "type": "y"}, {"tag": "P-1", "name": "a", "type": "b"},
                         {"tag": "P-001", "name": "a", "type": "b"}])
    assert any("1 to 3 letters" in x for x in e.value.errors) and any("listed twice" in x for x in e.value.errors)


def test_equipment_from_csv_with_the_plants_own_headings():
    csv = ("Equipment No;Description;Equipment Type;Location;ABC Class;Status\n"
           "RM-101;Raw mill main drive;Ball mill, 3.2 MW;Raw mill;A;running\n"
           "BF-201;Raw mill bag filter;Pulse-jet bag filter;Raw mill;B;\n"
           "NOT A TAG;Something;Thing;;;\n"
           "RM-101;Duplicate;Ball mill;;;\n").encode()
    got = ob.import_assets("register.csv", csv)
    assert [a["tag"] for a in got["rows"]] == ["RM-101", "BF-201"] and got["rows"][0]["criticality"] == "A"
    assert len(got["skipped"]) == 2 and "Line 4" in got["skipped"][0] and "twice" in got["skipped"][1]


def test_equipment_from_excel():
    xlsx = tiny_xlsx([["Tag", "Name", "Type", "Criticality"], ["K-401", "Kiln main drive", "Rotary kiln drive, 400 kW", "A"]])
    assert ob.import_assets("assets.xlsx", xlsx)["rows"] == [
        {"tag": "K-401", "name": "Kiln main drive", "type": "Rotary kiln drive, 400 kW", "area": "", "state": "running", "criticality": "A"}]


def test_people_need_a_senior_a_supervisor_and_someone_on_the_floor():
    people = ob.clean_people([{"name": "Suresh", "role": "senior", "honorific": "-ji"}, {"name": "Suresh", "role": "technician"}])
    assert [p["id"] for p in people] == ["suresh", "suresh2"]
    assert ob.people_problems(people) == ["a shift supervisor, who approves routed work orders"]
    with pytest.raises(ob.Invalid):
        ob.clean_people([{"name": "Anita", "role": "manager"}])


def test_a_jira_key_from_the_plant_name():
    assert ob.suggest_key("Shree Cement, Beawar Line 3") == "SCBL"
    assert ob.suggest_key("The Kotputli Works") == "KOT"


# ---------------------------------------------------------------- the wizard against the API, with a fake Jira

class ProjectJira(FakeJira):
    """FakeJira that also knows projects: lookups, key checks, creating one, and its issue types."""

    def __init__(self):
        super().__init__()
        self.projects = {"MNT": {"id": "10000", "key": "MNT", "name": "Maintenance"}, "OLD": {"id": "10001", "key": "OLD", "name": "Old plant"}}
        self.admin = True

    def handler(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        if self.down:
            raise httpx.ConnectError("jira is down", request=request)
        if method == "GET" and path == "/rest/api/3/myself":
            return httpx.Response(200, json={"accountId": "acc-1", "displayName": "Hunar bot"})
        if method == "GET" and path == "/rest/api/3/projectvalidate/key":
            key = request.url.params["key"]
            used = key in self.projects
            return httpx.Response(200, json={"errorMessages": [], "errors": {"projectKey": f"Project '{key}' uses this project key."} if used else {}})
        if method == "GET" and path.startswith("/rest/api/3/project/"):
            p = self.projects.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=p) if p else httpx.Response(404, json={"errorMessages": ["No project could be found"]})
        if method == "POST" and path == "/rest/api/3/project":
            body = json.loads(request.content)
            self.calls.append((method, path, body))
            if not self.admin:
                return httpx.Response(403, json={"errorMessages": ["You must have global administrator rights in order to create projects."]})
            self.projects[body["key"]] = {"id": str(10010 + len(self.projects)), "key": body["key"], "name": body["name"]}
            return httpx.Response(201, json={"id": int(self.projects[body["key"]]["id"]), "key": body["key"]})
        if method == "GET" and path.startswith("/rest/api/3/issue/createmeta/"):
            return httpx.Response(200, json={"issueTypes": [{"name": n} for n in ("Epic", "Task", "Sub-task", "Bug")]})
        if method == "POST" and path == "/rest/api/3/issue":
            body = json.loads(request.content)
            self.calls.append((method, path, body))
            key = body["fields"]["project"]["key"]
            self.n += 1
            return httpx.Response(201, json={"id": str(20000 + self.n), "key": f"{key}-{self.n}"})
        return super().handler(request)


def app_with(tmp_path, jira=None, **settings):
    settings.setdefault("approver_pin", None)
    return create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", **settings), live_client=FakeClient(),
                  jira_client=jira.client() if jira else None)


PEOPLE = [{"name": "Suresh", "role": "senior", "honorific": "-ji"}, {"name": "Kavita", "role": "supervisor"},
          {"name": "Imran", "role": "technician"}, {"name": "Divya", "role": "trainee"}]
ASSETS = [{"tag": "RM-101", "name": "Raw mill main drive", "type": "Ball mill drive, 3.2 MW", "area": "Raw mill", "criticality": "A"},
          {"tag": "BF-201", "name": "Raw mill bag filter", "type": "Pulse-jet bag filter", "area": "Raw mill", "criticality": "B"}]
RM_SOP = """# SOP-RM101-01 Raw mill drive RM-101: high bearing temperature

Applies to: RM-101

## Steps
1. Read the bearing temperature on the DCS. Above 85 C is high.
2. Check the lube oil pressure on the local gauge; it must be above 1.5 bar.
3. Isolate RM-101 at MCC panel 12, apply your personal lock and tag, and verify zero energy by a try-start.
4. Open the bearing inspection cover and check the oil rings turn freely.
5. Replace the oil filter element and top up the lube tank to the mark.
6. Remove your lock and restart the mill at low feed.
"""


def onboard(client, jira_mode="create"):
    """The whole wizard, the way the screen drives it. Returns the plant's id."""
    r = client.post("/api/onboard", json={"plant": "Kotputli Works, Line 1"})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert r.json()["profile"]["key"] == "KL" and r.json()["status"] == "draft"
    r = client.put(f"/api/onboard/{pid}/profile", json={"plant": "Kotputli Works, Line 1", "site": "Kotputli, Rajasthan",
                                                        "industry": "Cement", "languages": ["Hinglish", "Hindi"], "key": "KTP"})
    assert r.status_code == 200, r.text
    assert client.put(f"/api/onboard/{pid}/people", json={"people": PEOPLE}).status_code == 200
    assert client.put(f"/api/onboard/{pid}/equipment", json={"assets": ASSETS}).status_code == 200
    r = client.post(f"/api/onboard/{pid}/docs?name=SOP-RM101-01.md&kind=sop", content=RM_SOP.encode())
    assert r.status_code == 200, r.text
    doc = r.json()["doc"]
    assert doc["sop"]["applies"] == "RM-101" and marks(doc["sop"]) == ["-", "-", "I", "L", "L", "-"]
    loto = (ROOT / "seed" / "sops" / "SOP-GEN-LOTO-01.md").read_bytes()
    assert client.post(f"/api/onboard/{pid}/docs?name=loto.md&kind=sop", content=loto).status_code == 200
    plant = client.get(f"/api/onboard/{pid}").json()
    for d in plant["docs"]:
        r = client.patch(f"/api/onboard/{pid}/docs/{d['id']}", json={"review": "suresh"})
        assert r.status_code == 200, r.text
    if jira_mode == "create":
        r = client.post(f"/api/onboard/{pid}/jira", json={"mode": "create", "key": "KTP", "name": "Kotputli maintenance"})
    else:
        r = client.post(f"/api/onboard/{pid}/jira", json={"mode": "skip"})
    assert r.status_code == 200, r.text
    return pid


def test_the_whole_wizard_then_the_plant_is_live_on_its_own_app(tmp_path):
    jira = ProjectJira()
    app = app_with(tmp_path, jira)
    with TestClient(app) as client:
        assert client.get("/onboard").status_code == 200
        pid = onboard(client)
        made = [c for c in jira.calls if c[1] == "/rest/api/3/project"]
        assert len(made) == 1
        body = made[0][2]
        assert (body["key"], body["projectTypeKey"], body["leadAccountId"]) == ("KTP", "software", "acc-1")
        assert body["projectTemplateKey"] == ob.KANBAN and "Kotputli Works" in body["description"]

        plant = client.get(f"/api/onboard/{pid}").json()
        assert plant["ready"] and plant["jira"]["mode"] == "created" and plant["jira"]["url"].endswith("/browse/KTP")
        r = client.post(f"/api/onboard/{pid}/live")
        assert r.status_code == 200, r.text
        live = r.json()
        assert live["status"] == "live" and live["serving"] and live["links"]["floor"] == f"/p/{pid}/app#floor"

        # the plant's own app: its plant, people, machines and SOPs, with the marks the senior checked
        assert client.get(f"/p/{pid}/app").status_code == 200
        st = client.get(f"/p/{pid}/api/state").json()
        assert st["plant"]["plant"] == "Kotputli Works, Line 1" and st["plant"]["work_order_prefix"] == "KTP"
        assert st["plant"]["senior"] == {"name": "Suresh", "honorific": "-ji", "role": "Senior maintenance technician"}
        assert {p["id"]: p["name"] for p in st["people"]}["suresh"] == "Suresh-ji"
        assert [p["role"] for p in st["people"]] == ["technician", "trainee", "senior", "supervisor"]
        assert [a["tag"] for a in st["assets"]] == ["RM-101", "BF-201"]
        assert {s["id"] for s in st["sops"]} == {"SOP-RM101-01", "SOP-GEN-LOTO-01"}
        assert st["jira"]["project"] == "KTP" and st["agent_search"]["enabled"] is False
        assert app.state.plants[pid][0].state.store.sops["SOP-RM101-01"]["steps"][3]["loto"] is True

        # the sample plant is untouched
        main = client.get("/api/state").json()
        assert main["plant"]["plant"] == "Sample Cement Works, Line 2" and main["jira"]["project"] == "MNT"


def test_the_live_plant_runs_the_same_lockout_gate(tmp_path):
    jira = ProjectJira()
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                 jira_client=jira.client())
    with TestClient(app) as client:
        pid = onboard(client)
        client.post(f"/api/onboard/{pid}/live")
        with client.websocket_connect(f"/p/{pid}/ws/technician?user=imran") as ws:
            until(ws, "status")
            r = tool(ws, fake, "research", "r1", asset_tag="RM-101", query="bearing temperature high oil rings")
            held = [x for x in r["sop_steps"] if x["requires_isolation"]]
            assert held and all(x["text"] is None for x in held)
            assert "oil rings turn freely" not in json.dumps(r)


def test_a_work_order_at_the_new_plant_goes_to_its_own_jira_project(tmp_path):
    jira = ProjectJira()
    app = app_with(tmp_path, jira)
    with TestClient(app) as client:
        pid = onboard(client)
        client.post(f"/api/onboard/{pid}/live")
        sub = app.state.plants[pid][0]
        store = sub.state.store
        w = order(store, asset_tag="RM-101", problem="Bearing temperature high", parts=[])
        assert w.key == "KTP-1001"  # the plant's own prefix until Jira gives the real key
        store.raise_order(w.id)
        sub.state.jira.sync(w.id)
        issue = [c for c in jira.calls if c[1] == "/rest/api/3/issue"][-1][2]["fields"]
        assert issue["project"] == {"key": "KTP"} and issue["summary"] == "RM-101: Bearing temperature high"
        assert store.work_orders[w.id].jira_key.startswith("KTP-")


def test_go_live_waits_for_a_senior_to_check_every_sop(tmp_path):
    with TestClient(app_with(tmp_path, ProjectJira())) as client:
        pid = onboard(client)
        doc = client.get(f"/api/onboard/{pid}").json()["docs"][0]
        # a supervisor can't sign off lock-out marks
        r = client.patch(f"/api/onboard/{pid}/docs/{doc['id']}", json={"review": "kavita"})
        assert r.status_code == 422 and "senior" in r.json()["detail"]["message"]
        # changing a mark clears the senior's check, and go-live says why it waits
        r = client.patch(f"/api/onboard/{pid}/docs/{doc['id']}", json={"marks": [{"n": 6, "mark": "loto"}]})
        assert next(d for d in r.json()["docs"] if d["id"] == doc["id"])["reviewed_by"] == ""
        r = client.post(f"/api/onboard/{pid}/live")
        assert r.status_code == 422 and any("Lock-out marks checked" in e for e in r.json()["detail"]["errors"])
        client.patch(f"/api/onboard/{pid}/docs/{doc['id']}", json={"review": "suresh"})
        assert client.post(f"/api/onboard/{pid}/live").status_code == 200


def test_a_fresh_plant_lists_everything_it_still_needs(tmp_path):
    with TestClient(app_with(tmp_path)) as client:
        pid = client.post("/api/onboard", json={"plant": "Empty plant"}).json()["id"]
        checks = {c["id"]: c for c in client.get(f"/api/onboard/{pid}").json()["readiness"]}
        assert not any(checks[k]["ok"] for k in ("people", "equipment", "sops", "marks", "jira"))
        r = client.post(f"/api/onboard/{pid}/live")
        assert r.status_code == 422 and len(r.json()["detail"]["errors"]) == 5


def test_jira_key_checks(tmp_path):
    jira = ProjectJira()
    with TestClient(app_with(tmp_path, jira)) as client:
        pid = client.post("/api/onboard", json={"plant": "Kotputli Works"}).json()["id"]
        check = lambda key: client.get(f"/api/onboard/{pid}/jira/check?key={key}").json()
        assert check("KTP")["ok"] is True
        assert check("MNT")["ok"] is False and "sample plant" in check("MNT")["message"]  # never the sample's project
        old = check("OLD")
        assert old["ok"] is False and old["exists"] and old["name"] == "Old plant"
        assert check("1AB")["ok"] is False
        assert client.post(f"/api/onboard/{pid}/jira", json={"mode": "create", "key": "OLD"}).status_code == 422
        assert not [c for c in jira.calls if c[1] == "/rest/api/3/project"]


def test_connecting_an_existing_project(tmp_path):
    with TestClient(app_with(tmp_path, ProjectJira())) as client:
        pid = client.post("/api/onboard", json={"plant": "Old plant"}).json()["id"]
        r = client.post(f"/api/onboard/{pid}/jira", json={"mode": "existing", "key": "OLD"})
        assert r.status_code == 200 and r.json()["jira"]["mode"] == "existing" and r.json()["profile"]["key"] == "OLD"
        # the key can't drift away from the project now
        r = client.put(f"/api/onboard/{pid}/profile", json={"plant": "Old plant", "languages": ["English"], "key": "NEW"})
        assert r.status_code == 422
        assert client.post(f"/api/onboard/{pid}/jira", json={"mode": "existing", "key": "MNT"}).status_code == 409


def test_jira_refusing_or_down_leaves_the_plant_unchanged(tmp_path):
    jira = ProjectJira()
    with TestClient(app_with(tmp_path, jira)) as client:
        pid = client.post("/api/onboard", json={"plant": "Kotputli Works"}).json()["id"]
        jira.admin = False
        r = client.post(f"/api/onboard/{pid}/jira", json={"mode": "create", "key": "KTP"})
        assert r.status_code == 502 and "administrator" in r.json()["detail"]["message"]
        jira.admin, jira.down = True, True
        assert client.post(f"/api/onboard/{pid}/jira", json={"mode": "create", "key": "KTP"}).status_code == 502
        assert client.get(f"/api/onboard/{pid}").json()["jira"] == {"mode": ""}


def test_without_jira_the_plant_can_skip_it_and_go_live(tmp_path):
    with TestClient(app_with(tmp_path)) as client:
        assert client.get("/api/onboard/config").json()["jira"]["enabled"] is False
        pid = client.post("/api/onboard", json={"plant": "Kotputli Works"}).json()["id"]
        assert client.post(f"/api/onboard/{pid}/jira", json={"mode": "create", "key": "KTP"}).status_code == 409
        pid = onboard(client, jira_mode="skip")
        assert client.post(f"/api/onboard/{pid}/live").status_code == 200
        assert client.get(f"/p/{pid}/api/health").json()["jira"]["enabled"] is False


def test_live_plants_come_back_after_a_restart(tmp_path):
    with TestClient(app_with(tmp_path, ProjectJira())) as client:
        pid = onboard(client)
        client.post(f"/api/onboard/{pid}/live")
    again = app_with(tmp_path, ProjectJira())
    with TestClient(again) as client:
        assert client.get(f"/p/{pid}/api/state").json()["plant"]["plant"] == "Kotputli Works, Line 1"
        assert client.get("/api/onboard").json()["plants"][0]["status"] == "live"


def test_publishing_changes_reaches_the_running_plant(tmp_path):
    app = app_with(tmp_path, ProjectJira())
    with TestClient(app) as client:
        pid = onboard(client)
        client.post(f"/api/onboard/{pid}/live")
        assets = ASSETS + [{"tag": "K-401", "name": "Kiln main drive", "type": "Rotary kiln drive", "criticality": "A"}]
        client.put(f"/api/onboard/{pid}/equipment", json={"assets": assets})
        assert len(client.get(f"/p/{pid}/api/state").json()["assets"]) == 2  # not until it is published
        r = client.post(f"/api/onboard/{pid}/live")
        coverage = next(c for c in r.json()["readiness"] if c["id"] == "coverage")
        assert not coverage["ok"] and "K-401" in coverage["detail"]  # a warning, not a block
        assert len(client.get(f"/p/{pid}/api/state").json()["assets"]) == 3


def test_uploads_that_are_refused(tmp_path):
    with TestClient(app_with(tmp_path)) as client:
        pid = client.post("/api/onboard", json={"plant": "Kotputli Works"}).json()["id"]
        up = lambda name, data, kind="sop": client.post(f"/api/onboard/{pid}/docs?name={name}&kind={kind}", content=data)
        assert up("photo.jpg", b"\xff\xd8 not a document").status_code == 422
        assert up("manual.docx", b"x", kind="manual").status_code == 422
        assert up("scan.pdf", tiny_pdf([""])).status_code == 422  # no text: a scan
        assert up("ok.md", RM_SOP.encode()).status_code == 200
        r = up("copy.md", RM_SOP.encode())
        assert r.status_code == 422 and "already uploaded" in r.json()["detail"]["message"]
        assert up("big.pdf", b"%PDF" + b"0" * (ob.MAX_DOC_BYTES + 1)).status_code == 413
        r = up("maker.pdf", tiny_pdf(["Pump manual", "Section 4 maintenance of the pump bearings."]), kind="manual")
        assert r.status_code == 200 and r.json()["doc"]["kind"] == "manual" and "sop" not in r.json()["doc"]


def test_onboarding_needs_the_admin_pin_when_one_is_set(tmp_path):
    with TestClient(app_with(tmp_path, approver_pin="2468")) as client:
        assert client.get("/api/onboard/config").json()["pin_required"] is True
        assert client.get("/api/onboard").status_code == 403
        assert client.post("/api/onboard", json={"plant": "Kotputli"}).status_code == 403
        assert client.get("/api/onboard", headers={"X-Admin-Pin": "2468"}).status_code == 200
    with TestClient(app_with(tmp_path / "b", approver_pin="2468", admin_pin="1357")) as client:
        assert client.get("/api/onboard", headers={"X-Admin-Pin": "2468"}).status_code == 403  # ADMIN_PIN wins
        assert client.get("/api/onboard", headers={"X-Admin-Pin": "1357"}).status_code == 200


def test_drafts_can_be_removed_but_live_plants_cannot(tmp_path):
    with TestClient(app_with(tmp_path, ProjectJira())) as client:
        draft = client.post("/api/onboard", json={"plant": "Trial plant"}).json()["id"]
        assert client.delete(f"/api/onboard/{draft}").status_code == 200
        assert client.get(f"/api/onboard/{draft}").status_code == 404
        pid = onboard(client)
        client.post(f"/api/onboard/{pid}/live")
        assert client.delete(f"/api/onboard/{pid}").status_code == 422
        assert client.get("/api/onboard/..%2F..%2Fetc").status_code == 404


def test_equipment_import_endpoint_does_not_save(tmp_path):
    with TestClient(app_with(tmp_path)) as client:
        pid = client.post("/api/onboard", json={"plant": "Kotputli Works"}).json()["id"]
        r = client.post(f"/api/onboard/{pid}/equipment/import?name=list.csv", content=b"tag,name,type\nRM-101,Raw mill,Ball mill\n")
        assert r.status_code == 200 and r.json()["rows"][0]["tag"] == "RM-101"
        assert client.get(f"/api/onboard/{pid}").json()["assets"] == []
        assert client.post(f"/api/onboard/{pid}/equipment/import?name=list.csv", content=b"just,some,words\n").status_code == 422


def test_onboarding_can_be_switched_off(tmp_path):
    with TestClient(app_with(tmp_path, onboarding=False)) as client:
        assert client.get("/onboard").status_code == 404
        assert client.get("/api/onboard/config").status_code == 404


def test_a_word_file_that_would_unzip_huge_is_refused(monkeypatch):
    monkeypatch.setattr(ob, "MAX_UNZIPPED", 1000)
    docx = tiny_docx([("p", "x" * 5000)])
    with pytest.raises(ob.Invalid, match="too large inside"):
        ob.extract_text("big.docx", docx)
