"""Put the public reference documents (OEM manuals, industry guides) in Cloud Storage and index them with Agent Search.

    .venv/bin/python scripts/sync_reference.py               # upload, create what is missing, import, retrieval test
    .venv/bin/python scripts/sync_reference.py --test-only   # only the retrieval test against the existing index
    .venv/bin/python scripts/sync_reference.py --search "insulation resistance of a submersible motor"

What it does, idempotently:
  1. Mirrors data/original/all/** to gs://<HUNAR_DOCS_BUCKET>/reference/: the same private bucket as the SOPs, under a
     separate prefix, so the SOP import (sops/*.pdf) never sees these files. Files whose MD5 already matches are
     skipped, and every upload is checked against the MD5 that Cloud Storage reports back.
  2. Agent Search data store `hunar-reference` (global, unstructured, digital parser: no per-page parsing charge) and
     an Enterprise-tier search app `hunar-reference-search` on top, for extractive answers with page numbers.
  3. Imports reference/manuals/*.pdf and reference/public_docs/*.pdf (FULL reconciliation) and waits. The text
     extracts, news and Wikipedia files are stored but not indexed (the extracts would duplicate the PDFs).
  4. Runs a labelled retrieval test. Each question names the document(s) that answer it, picked from the text
     extracts before any run. It reports hit@1, hit@3 and latency, plus two questions about plant assets that no
     document here covers, to show what comes back when the library has no answer.

This index is separate from the SOP index on purpose: these manuals are not plant-approved procedures, and
agent_search.rank_steps() only accepts seed/sops documents. Nothing in the app reads this index yet.
Costs: about 45 MB of storage, indexing within the free tier, and about $0.004 per query (Enterprise tier).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import mimetypes
import statistics
import sys
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from hunar.config import load_settings  # noqa: E402
from sync_sops import DE, GCS, UPLOAD, Api, ensure_bucket, project_number  # noqa: E402

PREFIX = "reference"
INDEXED = ("manuals/*.pdf", "public_docs/*.pdf")

PUMPS = ("puiom00079593_en_a4", "puiom71569247_en_ltr", "puiom71569256_en_ltr")  # Flowserve centrifugal pumps
TESTS = [  # (question, documents that answer it)
    ("pump making gravel noise, discharge pressure low and swinging", PUMPS),  # cavitation / NPSH fault finding
    ("angular and offset misalignment between pump and motor shafts", PUMPS),
    ("packed gland leakage at start-up, how tight should the gland nuts be", PUMPS),
    ("minimum insulation resistance of the submersible motor before starting", ("puiom85392711_en_a4",)),
    ("SLM-6000 cartridge slurry seal installation", ("ssiomfis134_en_hl",)),
    ("SLM-6200 dual seal barrier inlet and outlet port orientation", ("ssiomfis159_en_hl",)),
    ("Chemiepac 958 mechanical seal", ("ssiomfis177_en_a5",)),
    ("installing a cartridge mechanical seal with setting plates or centering tabs",
     ("ssiomfis144_en_a5", "ssiomfis134_en_hl", "ssiomfis159_en_hl")),
    ("average thermal energy kcal per kg clinker in Indian cement plants", ("CementBenchmarking14_May_25",)),
    ("PAT scheme gate to gate specific energy consumption normalisation for cement", ("Cement",)),
    ("hot gas path inspection interval for a heavy-duty gas turbine", ("GER-3620-P",)),
    ("screw compressors on a central controller to save compressed air energy",
     ("manual-on-best-practices-in-indian-and-international-cement-plants", "CementBenchmarking14_May_25")),
    # The file is named "..._cement" but it is BEE's manual for the Batala/Jalandhar/Ludhiana foundry cluster.
    ("energy saving in induction furnaces in the foundry cluster", ("BEE_energy_conservation_cement",)),
]
GAPS = [  # seed/assets.json assets with no manual in this library
    "clinker belt conveyor running off near the tail pulley, seized return idler",  # CV-204
    "screw compressor high discharge temperature trip",  # C-301
]


def md5_b64(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return base64.b64encode(h.digest()).decode()


def remote_md5s(api: Api, bucket: str) -> dict[str, str]:
    out, token = {}, ""
    while True:
        page = api.ok(api.get(f"{GCS}/b/{bucket}/o?prefix={PREFIX}/&fields=items(name,md5Hash),nextPageToken"
                              + (f"&pageToken={token}" if token else "")), "list objects")
        out.update({o["name"]: o.get("md5Hash", "") for o in page.get("items", [])})
        token = page.get("nextPageToken")
        if not token:
            return out


def mirror(api: Api, bucket: str, src: Path) -> None:
    files = sorted(p for p in src.rglob("*") if p.is_file())
    have = remote_md5s(api, bucket)
    sent = 0
    for p in files:
        name, md5 = f"{PREFIX}/{p.relative_to(src).as_posix()}", md5_b64(p)
        if have.get(name) == md5:
            continue
        ctype = "text/plain; charset=utf-8" if p.suffix == ".txt" else mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        r = api.http.post(f"{UPLOAD}/b/{bucket}/o?uploadType=media&name={quote(name, safe='')}", content=p.read_bytes(),
                          headers=api._h({"Content-Type": ctype}), timeout=300)
        got = api.ok(r, f"upload {name}").get("md5Hash")
        if got != md5:
            raise SystemExit(f"upload {name}: MD5 mismatch (local {md5}, Cloud Storage {got})")
        sent += 1
    have = remote_md5s(api, bucket)
    bad = [p for p in files if have.get(f"{PREFIX}/{p.relative_to(src).as_posix()}") != md5_b64(p)]
    if bad:
        raise SystemExit(f"after upload, {len(bad)} files are missing or differ in gs://{bucket}/{PREFIX}/: {bad[:5]}")
    size = sum(p.stat().st_size for p in files) / 1e6
    print(f"gs://{bucket}/{PREFIX}/: {len(files)} files ({size:.1f} MB), {sent} uploaded, all MD5s match")


def ensure_data_store(api: Api, ds: str) -> None:
    base = f"{DE}/projects/{api.project}/locations/global/collections/default_collection"
    if api.get(f"{base}/dataStores/{ds}").status_code == 200:
        return
    op = api.ok(api.post(f"{base}/dataStores?dataStoreId={ds}", json={
        "displayName": "Hunar reference library (public manuals and guides)",
        "industryVertical": "GENERIC",
        "solutionTypes": ["SOLUTION_TYPE_SEARCH"],
        "contentConfig": "CONTENT_REQUIRED",
        "documentProcessingConfig": {"defaultParsingConfig": {"digitalParsingConfig": {}}}}), "create data store")
    api.wait(op, "create data store")
    print(f"created data store {ds} (digital parser)")


def ensure_engine(api: Api, engine: str, ds: str) -> None:
    base = f"{DE}/projects/{api.project}/locations/global/collections/default_collection"
    if api.get(f"{base}/engines/{engine}").status_code == 200:
        return
    op = api.ok(api.post(f"{base}/engines?engineId={engine}", json={
        "displayName": "Hunar reference search", "dataStoreIds": [ds], "solutionType": "SOLUTION_TYPE_SEARCH",
        "industryVertical": "GENERIC", "searchEngineConfig": {"searchTier": "SEARCH_TIER_ENTERPRISE"}}), "create search app")
    api.wait(op, "create search app")
    print(f"created search app {engine} (Enterprise tier)")


def import_docs(api: Api, ds: str, bucket: str) -> None:
    url = (f"{DE}/projects/{api.project}/locations/global/collections/default_collection/dataStores/{ds}"
           "/branches/default_branch/documents:import")
    uris = [f"gs://{bucket}/{PREFIX}/{g}" for g in INDEXED]
    op = api.ok(api.post(url, json={"gcsSource": {"inputUris": uris, "dataSchema": "content"},
                                    "reconciliationMode": "FULL"}), "import")
    t0 = time.time()
    op = api.wait(op, "import", timeout=1800)
    meta = op.get("metadata", {})
    print(f"imported in {time.time() - t0:.0f} s: success={meta.get('successCount')} failure={meta.get('failureCount', 0)}")
    if int(meta.get("failureCount", 0) or 0):
        print("  errors:", op.get("response", {}).get("errorSamples", [])[:3])


def search(api: Api, engine: str, query: str, n: int = 3) -> tuple[list[dict], float]:
    """[{doc, page, answer, score}] best first, and the round trip in ms."""
    url = (f"{DE}/projects/{api.project}/locations/global/collections/default_collection/engines/{engine}"
           "/servingConfigs/default_search:search")
    body = {"query": query, "pageSize": n,
            "contentSearchSpec": {"snippetSpec": {"returnSnippet": True},
                                  "extractiveContentSpec": {"maxExtractiveAnswerCount": 1, "maxExtractiveSegmentCount": 1,
                                                            "returnExtractiveSegmentScore": True}}}
    t0 = time.perf_counter()
    data = api.ok(api.post(url, json=body), "search")
    ms = (time.perf_counter() - t0) * 1000
    out = []
    for res in data.get("results", []):
        d = (res.get("document") or {}).get("derivedStructData") or {}
        ans = (d.get("extractive_answers") or [{}])[0]
        seg = (d.get("extractive_segments") or [{}])[0]
        text = ans.get("content") or seg.get("content") or ((d.get("snippets") or [{}])[0].get("snippet") or "")
        out.append({"doc": PurePosixPath(d.get("link", "")).stem, "page": ans.get("pageNumber") or seg.get("pageNumber"),
                    "answer": " ".join(text.split()), "score": seg.get("relevanceScore")})
    return out, ms


def show(rank: int, h: dict, width: int = 150) -> str:
    score = f" seg={h['score']:.2f}" if isinstance(h["score"], (int, float)) else ""
    return f"    {rank}. {h['doc']} p.{h['page'] or '?'}{score}: {h['answer'][:width]}"


def retrieval_test(api: Api, engine: str) -> bool:
    for attempt in range(20):  # a fresh index can take a few minutes to serve
        hits, _ = search(api, engine, TESTS[0][0])
        if hits:
            break
        print(f"  index not serving yet, retrying in 30 s ({attempt + 1}/20)...")
        time.sleep(30)
    else:
        print("index still empty after 10 minutes")
        return False
    top1 = top3 = 0
    times, scores = [], []
    print(f"\nRetrieval test: {len(TESTS)} labelled questions on {engine}")
    for q, want in TESTS:
        hits, ms = search(api, engine, q)
        times.append(ms)
        docs = [h["doc"] for h in hits]
        ok1, ok3 = bool(docs) and docs[0] in want, any(d in want for d in docs[:3])
        top1, top3 = top1 + ok1, top3 + ok3
        if hits and isinstance(hits[0]["score"], (int, float)):
            scores.append(hits[0]["score"])
        print(f"\n[{'PASS' if ok1 else 'top3' if ok3 else 'MISS'}] {q}  ({ms:.0f} ms)  expected {' | '.join(want)}")
        for i, h in enumerate(hits, 1):
            print(show(i, h))
    print("\nCoverage gaps (no manual for these assets in the library):")
    for q in GAPS:
        hits, ms = search(api, engine, q)
        times.append(ms)
        print(f"\n[gap] {q}  ({ms:.0f} ms)")
        for i, h in enumerate(hits, 1):
            print(show(i, h))
    times.sort()
    print(f"\nhit@1 {top1}/{len(TESTS)}   hit@3 {top3}/{len(TESTS)}   "
          f"latency p50 {statistics.median(times):.0f} ms, max {times[-1]:.0f} ms ({len(times)} queries)")
    if scores:
        print(f"top segment score on labelled questions: min {min(scores):.2f}, median {statistics.median(scores):.2f}")
    return top3 == len(TESTS)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="hunar-reference-search")
    ap.add_argument("--data-store", default="hunar-reference")
    ap.add_argument("--src", type=Path, default=ROOT / "data" / "original" / "all")
    ap.add_argument("--test-only", action="store_true", help="only run the retrieval test")
    ap.add_argument("--search", help="only run this one query")
    a = ap.parse_args()
    s = load_settings()
    if not s.project:
        raise SystemExit("no Google Cloud project (set GOOGLE_CLOUD_PROJECT or run gcloud auth application-default login)")
    api = Api(s.project)
    if a.search:
        hits, ms = search(api, a.engine, a.search, n=5)
        print(f"{a.search!r}: {len(hits)} results in {ms:.0f} ms")
        for i, h in enumerate(hits, 1):
            print(show(i, h, 400))
        return 0 if hits else 1
    if not a.test_only:
        if not a.src.is_dir():
            raise SystemExit(f"no source folder {a.src}")
        number = project_number(api)
        bucket = s.docs_bucket or f"hunar-docs-{number}"
        ensure_bucket(api, bucket, number)
        mirror(api, bucket, a.src)
        ensure_data_store(api, a.data_store)
        ensure_engine(api, a.engine, a.data_store)
        import_docs(api, a.data_store, bucket)
    return 0 if retrieval_test(api, a.engine) else 1


if __name__ == "__main__":
    sys.exit(main())
