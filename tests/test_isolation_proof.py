"""How a plant shows a machine is isolated is its own choice, made at onboarding: a personal lock, a permit to work or
a trapped key, with or without a try-start. How to isolate each machine always comes from the plant's own SOPs."""

import json

import pytest
from fastapi.testclient import TestClient

from hunar import gates, prompts
from hunar import onboarding as ob
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, heard
from .test_flow import until
from .test_improvements import tool
from .test_onboarding import ProjectJira, onboard


# ---- the gate ----
PERMIT = {"method": "permit", "try_start": True}
KEY_ONLY = {"method": "key", "try_start": False}


def test_a_plant_set_up_before_the_choice_keeps_the_personal_lock():
    assert gates.isolation_of({}) == gates.isolation_of(None) == {"method": "lock", "try_start": True}
    assert gates.isolation_of({"isolation": {"method": "nonsense"}}) == {"method": "lock", "try_start": True}
    assert gates.isolation_of({"isolation": {"method": "permit", "try_start": False}}) == {"method": "permit", "try_start": False}
    assert gates.proof_text() == gates.ISOLATION_PROOF == "their lock number and that the try-start failed"
    assert gates.proof_text(KEY_ONLY) == "their key number"


@pytest.mark.parametrize("heard_text", [
    "Permit number 2231 mil gaya, try start kiya, start nahi hua.",
    "PTW-2231 is with me and the try start failed.",
    "परमिट नंबर 2231 है, स्टार्ट नहीं हुआ।",
    "பெர்மிட் நம்பர் 2231, ஸ்டார்ட் ஆகல.",
])
def test_a_permit_plant_hears_the_permit_number(heard_text):
    ok, why = gates.confirms_isolation("2231", heard_text, isolation=PERMIT)
    assert ok, why


def test_a_permit_plant_does_not_take_a_lock_number_or_a_question():
    ok, why = gates.confirms_isolation("47", "Lock number 47 laga diya, start nahi hua.", isolation=PERMIT)
    assert not ok and "permit number" in why
    ok, why = gates.confirms_isolation("2231", "Permit 2231 kaise milega? Start nahi hua.", isolation=PERMIT)
    assert not ok
    ok, why = gates.confirms_isolation("2231", "Permit number 2231 hai.", isolation=PERMIT)
    assert not ok and "try-start" in why


def test_a_key_plant_without_a_try_start():
    assert gates.confirms_isolation("12", "Chaabi number 12 mere paas hai.", isolation=KEY_ONLY)[0]
    assert gates.confirms_isolation("12", "சாவி நம்பர் 12 என் கிட்ட இருக்கு.", isolation=KEY_ONLY)[0]
    ok, why = gates.confirms_isolation("12", "Lock 12 laga diya.", isolation=KEY_ONLY)
    assert not ok and "key number" in why


LOCK_ONLY = {"method": "lock", "try_start": False}


@pytest.mark.parametrize("number,said,isolation", [
    ("47", "பூட்டு நம்பர் 47 போட்டாச்சு.", LOCK_ONLY),           # Tamil "lock", in Tamil script
    ("47", "Pootu number 47 pottachu.", LOCK_ONLY),            # the same in Latin letters (Tanglish)
    ("47", "Poottu 47 pottachu, start aagala.", None),         # with the try-start, on the default plant
    ("12", "Saavi number 12 en kitta irukku.", KEY_ONLY),      # Tamil "key", Tanglish
    ("12", "Chaavi 12 eduthutten.", KEY_ONLY),
    ("12", "சாவியை 12 எடுத்துட்டேன்.", KEY_ONLY),                # "the key", with its case ending
])
def test_tamil_speakers_can_say_lock_and_key_in_tamil(number, said, isolation):
    ok, why = gates.confirms_isolation(number, said, isolation=isolation)
    assert ok, f"{said}: {why}"


def test_tamil_put_is_not_tamil_lock():
    """"pottu" (put) sounds like "pootu" (lock): putting a number down is not a lock number."""
    assert not gates.confirms_isolation("47", "47 pottu, start aagala.")[0]
    assert not gates.confirms_isolation("47", "Pootu 47 eppadi podanum?", isolation=LOCK_ONLY)[0]  # a question


@pytest.mark.parametrize("said", ["Pehle machine ka taala lagao.", "Muthalla pootu podunga, apram sollunga.",
                                  "Saavi eduthutu sollunga.", "Chaabi number batao."])
def test_hunar_saying_it_in_latin_letters_counts_as_isolate_first(said):
    assert gates.mentions_isolation(said), said


def test_the_personal_lock_still_works_as_before():
    assert gates.confirms_isolation("47", "Lock number 47 laga diya, try start kiya, start nahi hua.")[0]
    assert not gates.confirms_isolation("47", "Lock number 47 laga diya.")[0]  # no try-start


@pytest.mark.parametrize("said", ["Lock 47 is on and the try start failed.", "Lock number 47, try-start failed.",
                                  "Lock 47 applied, it failed to start.", "Lock 47 laga diya, try start fail ho gaya."])
def test_the_words_hunar_asks_for_are_accepted(said):
    """Hunar asks for "the try-start failed"; the gate used to accept only "it did not start" in English."""
    assert gates.confirms_isolation("47", said)[0], said


@pytest.mark.parametrize("said", ["Lock 47 laga diya, try start fail hoga?", "Lock 47 laga diya. Will the start fail?"])
def test_a_start_that_may_fail_later_is_not_a_failed_start(said):
    assert not gates.confirms_isolation("47", said)[0], said


# ---- what Hunar says and asks for ----
def plant(method="permit", try_start=True) -> dict:
    p = json.loads((ROOT / "seed" / "plant.json").read_text())
    return {**p, "isolation": {"method": method, "try_start": try_start}}


def test_the_prompt_asks_for_the_plants_proof():
    text = prompts.technician(plant("permit"), {})
    assert "their permit number and that the try-start failed" in text and "lock number" not in text
    text = prompts.technician(plant("key", try_start=False), {})
    assert "says their key number." in text and "try-start failed" not in text


# ---- onboarding ----
def test_the_profile_keeps_the_choice_and_refuses_an_unknown_one():
    base = {"plant": "Vizag Steel, SMS-2", "key": "VSP", "languages": ["English"]}
    assert ob.clean_profile(base)["isolation"] == {"method": "lock", "try_start": True}  # an older screen sends none
    assert ob.clean_profile({**base, "isolation": {"method": "permit", "try_start": False}})["isolation"] == \
        {"method": "permit", "try_start": False}
    with pytest.raises(ob.Invalid) as e:
        ob.clean_profile({**base, "isolation": {"method": "padlock"}})
    assert "personal lock, permit to work, trapped key" in e.value.errors[0]


def test_the_wizard_lists_the_choices_and_a_new_plant_starts_on_the_lock(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=FakeClient())
    with TestClient(app) as client:
        cfg = client.get("/api/onboard/config").json()
        assert [m["id"] for m in cfg["isolation_methods"]] == ["lock", "permit", "key"]
        assert all(m["label"] and m["help"] and m["example"] for m in cfg["isolation_methods"])
        r = client.post("/api/onboard", json={"plant": "Vizag Steel, SMS-2"})
        assert r.json()["profile"]["isolation"] == {"method": "lock", "try_start": True}


def test_a_permit_plant_goes_live_and_its_floor_asks_for_the_permit(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                 jira_client=ProjectJira().client())
    with TestClient(app) as client:
        pid = onboard(client)
        prof = client.get(f"/api/onboard/{pid}").json()["profile"]
        r = client.put(f"/api/onboard/{pid}/profile", json={**prof, "isolation": {"method": "permit", "try_start": True}})
        assert r.status_code == 200, r.text
        assert "isolation shown by permit number + try-start" in r.json()["readiness"][0]["detail"]
        assert client.post(f"/api/onboard/{pid}/live").status_code == 200
        seed = json.loads((tmp_path / "plants" / pid / "seed" / "plant.json").read_text())
        assert seed["isolation"] == {"method": "permit", "try_start": True}
        assert client.get(f"/p/{pid}/api/state").json()["plant"]["isolation"]["method"] == "permit"

        with client.websocket_connect(f"/p/{pid}/ws/technician?user=imran") as ws:
            until(ws, "status")
            cfg = fake.configs[-1]
            system = str(cfg.system_instruction)
            assert "their permit number and that the try-start failed" in system
            confirm = next(d for t in cfg.tools for d in t.function_declarations if d.name == "confirm_isolation")
            assert "permit number" in confirm.description

            # research for hands-on work names the plant's own isolation step, and asks for the permit
            r = tool(ws, fake, "research", "r1", asset_tag="RM-101", query="open bearing inspection cover check oil rings")
            assert "Isolate RM-101 at MCC panel 12" in r["isolation_required"]["tell_technician"]
            assert "permit number" in r["isolation_required"]["tell_technician"]

            # a lock number is not this plant's proof; the permit number is
            fake.session.push(heard("Lock number 47 laga diya, start nahi hua."))
            r = tool(ws, fake, "confirm_isolation", "i1", asset_tag="RM-101", lock_number="47")
            assert r["ok"] is False and "permit number" in r["error"]
            fake.session.push(heard("Permit number 2231 mil gaya, try start kiya, start nahi hua."))
            r = tool(ws, fake, "confirm_isolation", "i2", asset_tag="RM-101", lock_number="2231")
            assert r["ok"] and r["lock"] == "2231" and r["proof"] == "permit"
            card, _ = until(ws, "loto")
            assert card["state"] == "isolated" and card["proof"] == "permit"
