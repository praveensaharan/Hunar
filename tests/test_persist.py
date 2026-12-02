"""The state mirror (hunar/persist.py): data/ restored at start and copied back, so a redeploy keeps it."""

import json
import os

from fastapi.testclient import TestClient

from hunar import persist
from hunar.app import create
from hunar.config import ROOT, load_settings


def touch(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def bump(path, text):
    """Write and move the modified time on, so a same-size rewrite within one clock tick still counts as a change."""
    before = path.stat().st_mtime_ns if path.exists() else 0
    touch(path, text)
    os.utime(path, ns=(before + 10_000_000, before + 10_000_000))


def test_restore_copies_the_mirror_into_data(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    touch(mirror / "work_orders.json", "[1]")
    touch(mirror / "clips" / "kh-1.wav", "RIFF")
    touch(mirror / "plants" / "ktp" / "state" / "events.jsonl", "{}\n")
    m = persist.Mirror(data, mirror)
    assert m.restore() == 3
    assert (data / "work_orders.json").read_text() == "[1]"
    assert (data / "plants" / "ktp" / "state" / "events.jsonl").exists()
    # what was just restored is not copied straight back
    assert m.sync() == (0, 0)


def test_sync_copies_new_and_changed_files_only(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    mirror.mkdir()
    touch(data / "know_how.json", "[]")
    touch(data / "events.jsonl", "a\n")
    m = persist.Mirror(data, mirror)
    assert m.sync() == (2, 0)
    assert m.sync() == (0, 0)
    bump(data / "events.jsonl", "a\nb\n")
    assert m.sync() == (1, 0)
    assert (mirror / "events.jsonl").read_text() == "a\nb\n"


def test_half_written_files_are_never_mirrored(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    mirror.mkdir()
    touch(data / "know_how.tmp", "[")  # the store's write-then-rename
    touch(data / "plants" / "ktp" / "seed.tmp" / "plant.json", "{")  # onboarding's go-live folder before its rename
    touch(data / "plants" / "ktp" / "plant.json", "{}")
    m = persist.Mirror(data, mirror)
    assert m.sync() == (1, 0)
    assert not (mirror / "know_how.tmp").exists()
    assert not (mirror / "plants" / "ktp" / "seed.tmp").exists()


def test_removals_reach_the_mirror_and_empty_folders_go(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    touch(mirror / "plants" / "draft" / "plant.json", "{}")
    touch(mirror / "plants" / "draft" / "docs" / "a.pdf", "%PDF")
    touch(mirror / "alerts.json", "[]")
    m = persist.Mirror(data, mirror)
    m.restore()
    for f in (data / "plants" / "draft" / "docs" / "a.pdf", data / "plants" / "draft" / "plant.json", data / "alerts.json"):
        f.unlink()
    assert m.sync() == (0, 3)
    assert not (mirror / "plants" / "draft").exists()
    assert not (mirror / "alerts.json").exists()
    assert mirror.is_dir()


def test_stop_makes_a_last_pass(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    mirror.mkdir()
    m = persist.Mirror(data, mirror, every=3600)
    m.start()
    touch(data / "work_orders.json", "[2]")
    m.stop()
    assert (mirror / "work_orders.json").read_text() == "[2]"


def test_a_missing_mirror_folder_turns_it_off(tmp_path):
    s = load_settings(data_dir=tmp_path / "data", seed_dir=ROOT / "seed", state_mirror=tmp_path / "not-mounted")
    assert persist.from_settings(s) is None
    assert persist.from_settings(load_settings(data_dir=tmp_path / "data", seed_dir=ROOT / "seed")) is None


def test_the_app_starts_from_the_mirror_and_writes_back_to_it(tmp_path):
    data, mirror = tmp_path / "data", tmp_path / "mirror"
    # a work order left by the last revision
    first = create(load_settings(data_dir=tmp_path / "old", seed_dir=ROOT / "seed", approver_pin=None))
    w = first.state.store.draft_order(asset_tag="P-101", problem="leak at the seal", action="Replace the mechanical seal",
                                      parts=[], priority="high", readback="")
    touch(mirror / "work_orders.json", (tmp_path / "old" / "work_orders.json").read_text("utf-8"))

    s = load_settings(data_dir=data, seed_dir=ROOT / "seed", approver_pin=None, state_mirror=mirror, state_sync=3600)
    with TestClient(create(s)) as client:
        app = client.app
        assert app.state.mirror is not None
        assert w.id in app.state.store.work_orders
        app.state.store.log("turn_end")
    # shutdown made the last pass: the new event reached the mirror
    events = [json.loads(x) for x in (mirror / "events.jsonl").read_text("utf-8").splitlines()]
    assert events[-1]["kind"] == "turn_end"
