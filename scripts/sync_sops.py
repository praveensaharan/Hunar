"""Put the plant's SOPs in Cloud Storage and index them with Agent Search (formerly Vertex AI Search).

    .venv/bin/python scripts/sync_sops.py            # render, upload, create what is missing, import, smoke-test
    .venv/bin/python scripts/sync_sops.py --search "pump making gravel noise, pressure low" --asset P-101

What it does, idempotently:
  1. Renders every seed/sops/*.md as the PDF a plant would hand over (headless Chromium).
  2. Bucket gs://hunar-docs-<project number> (asia-south1, uniform access, no public access); uploads sops/<id>.pdf.
  3. Agent Search data store `hunar-sops` (global, unstructured, layout parser, layout-based chunks of 100 tokens
     with ancestor headings) and search app `hunar-search` on top of it.
  4. Imports gs://.../sops/*.pdf (FULL reconciliation, so removed SOPs leave the index) and waits.
  5. Runs a smoke query and prints the step ids it maps to, the same way the app does.

Then set AGENT_SEARCH_ENGINE=hunar-search (and HUNAR_DOCS_BUCKET) for the app. Auth: Application Default Credentials.
Costs: storage of a few hundred KB (free tier) and about $0.004 per search query.
"""

from __future__ import annotations

import argparse
import asyncio
import html
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hunar import agent_search  # noqa: E402
from hunar.config import load_settings  # noqa: E402
from hunar.store import load_sops  # noqa: E402

DE = "https://discoveryengine.googleapis.com/v1"
GCS = "https://storage.googleapis.com/storage/v1"
UPLOAD = "https://storage.googleapis.com/upload/storage/v1"

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 10.5pt; color: #111; }
.plant { font-size: 9pt; color: #555; border-bottom: 2px solid #111; padding-bottom: 4px; margin-bottom: 10px; }
h1 { font-size: 15pt; margin: 6px 0 2px; }
table.ctl { border-collapse: collapse; margin: 8px 0 14px; font-size: 9pt; }
table.ctl td { border: 1px solid #999; padding: 3px 8px; }
h2 { font-size: 11.5pt; margin: 12px 0 6px; }
ol li { margin: 0 0 7px; line-height: 1.4; }
.tag { display: inline-block; font-size: 8pt; font-weight: bold; border: 1px solid #b00; color: #b00; padding: 0 4px; margin-left: 6px; }
.foot { margin-top: 18px; font-size: 8pt; color: #666; border-top: 1px solid #ccc; padding-top: 4px; }
"""


def sop_html(sop: dict, plant: str) -> str:
    steps = []
    for st in sop["steps"]:
        tag = ('<span class="tag">LOCK-OUT REQUIRED</span>' if st["loto"] else
               '<span class="tag">ISOLATION STEP</span>' if st["isolate"] else "")
        steps.append(f"<li>{html.escape(st['text'])}{tag}</li>")
    applies = "All equipment" if sop["applies"] == "all" else sop["applies"]
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{sop['id']}</title><style>{CSS}</style></head><body>
<div class="plant">{html.escape(plant)} · Maintenance department · Controlled document</div>
<h1>{sop['id']} {html.escape(sop['title'])}</h1>
<table class="ctl"><tr><td>Document</td><td>{sop['id']}</td><td>Applies to</td><td>{html.escape(applies)}</td></tr>
<tr><td>Revision</td><td>3</td><td>Owner</td><td>Maintenance in-charge</td></tr></table>
<h2>Steps</h2><ol>{''.join(steps)}</ol>
<div class="foot">Steps marked LOCK-OUT REQUIRED are done only after isolation at the MCC with your personal lock and a failed
try-start (SOP-GEN-LOTO-01). Sample plant: written for the Hunar prototype.</div></body></html>"""


def render_pdfs(sops: dict, plant: str, out: Path) -> list[Path]:
    from playwright.sync_api import sync_playwright

    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page()
        for sop in sops.values():
            page.set_content(sop_html(sop, plant), wait_until="load")
            path = out / f"{sop['id']}.pdf"
            page.pdf(path=str(path), format="A4", print_background=True)
            paths.append(path)
        browser.close()
    return paths


class Api:
    def __init__(self, project: str):
        self.project = project
        self.token = agent_search.Token()
        self.http = httpx.Client(timeout=60)

    def _h(self, extra: dict | None = None) -> dict:
        return {"Authorization": f"Bearer {self.token.get()}", "X-Goog-User-Project": self.project, **(extra or {})}

    def get(self, url: str) -> httpx.Response:
        return self.http.get(url, headers=self._h())

    def post(self, url: str, json=None, content=None, headers=None) -> httpx.Response:
        return self.http.post(url, json=json, content=content, headers=self._h(headers))

    def put(self, url: str, json) -> httpx.Response:
        return self.http.put(url, json=json, headers=self._h())

    def ok(self, r: httpx.Response, what: str) -> dict:
        if r.status_code >= 300:
            raise SystemExit(f"{what} failed: HTTP {r.status_code} {r.text[:800]}")
        return r.json() if r.content else {}

    def wait(self, op: dict, what: str, timeout: float = 900) -> dict:
        name, t0 = op.get("name"), time.time()
        while not op.get("done"):
            if time.time() - t0 > timeout:
                raise SystemExit(f"{what}: still running after {timeout:.0f} s ({name})")
            time.sleep(5)
            op = self.ok(self.get(f"{DE}/{name}"), what)
        if "error" in op:
            raise SystemExit(f"{what} failed: {op['error']}")
        return op


def project_number(api: Api) -> str:
    r = api.ok(api.get(f"https://cloudresourcemanager.googleapis.com/v1/projects/{api.project}"), "project lookup")
    return r["projectNumber"]


def ensure_bucket(api: Api, bucket: str, number: str) -> None:
    r = api.get(f"{GCS}/b/{bucket}")
    if r.status_code == 404:
        api.ok(api.post(f"{GCS}/b?project={api.project}", json={
            "name": bucket, "location": "ASIA-SOUTH1",
            "iamConfiguration": {"uniformBucketLevelAccess": {"enabled": True}, "publicAccessPrevention": "enforced"},
            "labels": {"app": "hunar"}}), "create bucket")
        print(f"created gs://{bucket} (asia-south1)")
    else:
        api.ok(r, "bucket lookup")
    # The Agent Search service agent reads the documents for import.
    agent = f"serviceAccount:service-{number}@gcp-sa-discoveryengine.iam.gserviceaccount.com"
    pol = api.ok(api.get(f"{GCS}/b/{bucket}/iam"), "bucket policy")
    binding = next((b for b in pol.get("bindings", []) if b["role"] == "roles/storage.objectViewer"), None)
    if not binding or agent not in binding["members"]:
        if binding:
            binding["members"].append(agent)
        else:
            pol.setdefault("bindings", []).append({"role": "roles/storage.objectViewer", "members": [agent]})
        api.ok(api.put(f"{GCS}/b/{bucket}/iam", pol), "grant Agent Search read access")
        print(f"granted {agent} read access")


def upload(api: Api, bucket: str, paths: list[Path]) -> None:
    for p in paths:
        api.ok(api.post(f"{UPLOAD}/b/{bucket}/o?uploadType=media&name=sops/{p.name}", content=p.read_bytes(),
                        headers={"Content-Type": "application/pdf"}), f"upload {p.name}")
    print(f"uploaded {len(paths)} SOP PDFs to gs://{bucket}/sops/")


def ensure_data_store(api: Api, ds: str) -> None:
    base = f"{DE}/projects/{api.project}/locations/global/collections/default_collection"
    if api.get(f"{base}/dataStores/{ds}").status_code == 200:
        return
    op = api.ok(api.post(f"{base}/dataStores?dataStoreId={ds}", json={
        "displayName": "Hunar plant SOPs",
        "industryVertical": "GENERIC",
        "solutionTypes": ["SOLUTION_TYPE_SEARCH"],
        "contentConfig": "CONTENT_REQUIRED",
        "documentProcessingConfig": {
            "defaultParsingConfig": {"layoutParsingConfig": {}},
            "chunkingConfig": {"layoutBasedChunkingConfig": {"chunkSize": 100, "includeAncestorHeadings": True}},
        }}), "create data store")
    api.wait(op, "create data store")
    print(f"created data store {ds} (layout parser, 100-token chunks)")


def ensure_engine(api: Api, engine: str, ds: str, tier: str) -> None:
    base = f"{DE}/projects/{api.project}/locations/global/collections/default_collection"
    if api.get(f"{base}/engines/{engine}").status_code == 200:
        return
    op = api.ok(api.post(f"{base}/engines?engineId={engine}", json={
        "displayName": "Hunar SOP search", "dataStoreIds": [ds], "solutionType": "SOLUTION_TYPE_SEARCH",
        "industryVertical": "GENERIC", "searchEngineConfig": {"searchTier": tier}}), "create search app")
    api.wait(op, "create search app")
    print(f"created search app {engine} ({tier})")


def import_docs(api: Api, ds: str, bucket: str) -> None:
    url = (f"{DE}/projects/{api.project}/locations/global/collections/default_collection/dataStores/{ds}"
           "/branches/default_branch/documents:import")
    op = api.ok(api.post(url, json={"gcsSource": {"inputUris": [f"gs://{bucket}/sops/*.pdf"], "dataSchema": "content"},
                                    "reconciliationMode": "FULL"}), "import")
    t0 = time.time()
    op = api.wait(op, "import")
    meta = op.get("metadata", {})
    print(f"imported in {time.time() - t0:.0f} s: success={meta.get('successCount')} failure={meta.get('failureCount', 0)}")


async def smoke(project: str, engine: str, query: str, tag: str) -> bool:
    s = agent_search.AgentSearch(project, engine=engine, timeout=15)
    sops = load_sops(ROOT / "seed" / "sops")
    for attempt in range(30):  # a fresh index can take a few minutes to serve
        t0 = time.perf_counter()
        chunks = await s.chunks(query)
        ms = (time.perf_counter() - t0) * 1000
        hits = agent_search.rank_steps(chunks, sops, tag, query)
        if hits:
            print(f"\nsearch {query!r} (asset {tag or 'any'}): {len(chunks)} chunks in {ms:.0f} ms")
            for c in chunks[:5]:
                print(f"  chunk {c['sop_id']}: {c['content'][:90].replace(chr(10), ' ')}...")
            print("  steps:", ", ".join(f"{sop['id']}#{st['n']}" for sop, st in hits))
            return True
        print(f"  not serving yet ({len(chunks)} chunks), retrying in 20 s...")
        await asyncio.sleep(20)
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="hunar-search")
    ap.add_argument("--data-store", default="hunar-sops")
    ap.add_argument("--tier", default="SEARCH_TIER_STANDARD", choices=["SEARCH_TIER_STANDARD", "SEARCH_TIER_ENTERPRISE"])
    ap.add_argument("--search", help="only run this query against the existing index")
    ap.add_argument("--asset", default="P-101")
    ap.add_argument("--skip-import", action="store_true")
    a = ap.parse_args()
    s = load_settings()
    if not s.project:
        raise SystemExit("no Google Cloud project (set GOOGLE_CLOUD_PROJECT or run gcloud auth application-default login)")
    if a.search:
        return 0 if asyncio.run(smoke(s.project, a.engine, a.search, a.asset)) else 1
    api = Api(s.project)
    number = project_number(api)
    bucket = s.docs_bucket or f"hunar-docs-{number}"
    sops = load_sops(s.seed_dir / "sops")
    with tempfile.TemporaryDirectory() as tmp:
        plant = json.loads((s.seed_dir / "plant.json").read_text("utf-8"))["plant"]
        paths = render_pdfs(sops, plant, Path(tmp))
        print(f"rendered {len(paths)} SOP PDFs")
        ensure_bucket(api, bucket, number)
        upload(api, bucket, paths)
    ensure_data_store(api, a.data_store)
    ensure_engine(api, a.engine, a.data_store, a.tier)
    if not a.skip_import:
        import_docs(api, a.data_store, bucket)
    ok = asyncio.run(smoke(s.project, a.engine, "pump making gravel noise inside, discharge pressure low and swinging", "P-101"))
    print(f"\nSet for the app:\n  AGENT_SEARCH_ENGINE={a.engine}\n  HUNAR_DOCS_BUCKET={bucket}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
