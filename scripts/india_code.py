#!/usr/bin/env python3
"""Collect the public India Code DSpace catalogue for Central and State/UT Acts.

Examples:
  python3 scripts/india_code.py --scope central --output /tmp/india-central
  python3 scripts/india_code.py --scope all --output /tmp/india-all

Output is a new snapshot directory. Only collection membership is asserted.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import UUID

BASE = "https://indiacode.gov.in"
API = BASE + "/server/api"
TOP = API + "/core/communities/search/top"
BROWSE = API + "/discover/browses/title/items"


def get_json(url):
    request = Request(url, headers={"Accept": "application/json",
        "User-Agent": "NyayLean/0.1 (public legislation index; github.com/rajatyadav2505/NyayLean)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=90) as response:
                return json.load(response)
        except HTTPError as err:
            if err.code not in (429, 502, 503, 504) or attempt == 2:
                raise
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def pages(endpoint, field, size, fetch, **params):
    """Reject a changing denominator, a repeated page, or an incomplete catalogue."""
    urlparams = dict(params, size=size)
    expected = None
    visited = set()
    page = 0
    while True:
        response = fetch(endpoint + "?" + urlencode(dict(urlparams, page=page)))
        stats = response["page"]
        total = stats["totalElements"]
        if expected is None:
            expected = total
        if total != expected or stats["number"] != page:
            raise ValueError(f"source pagination changed on page {page}: {stats}")
        items = response.get("_embedded", {}).get(field, [])
        if (not items and len(visited) < total) or len(items) > size:
            raise ValueError(f"invalid page size for {endpoint} page {page}")
        for item in items:
            key = str(UUID(item["uuid"]))
            if key in visited:
                raise ValueError(f"duplicate {field} ID {key}")
            visited.add(key)
            yield item
        page += 1
        if page >= stats["totalPages"]:
            break
    if len(visited) != expected:
        raise ValueError(f"{endpoint}: observed {len(visited)} of {expected}")


def jurisdiction(item):
    uid = str(UUID(item["uuid"]))
    return dict(id=uid, title=item["name"], handle=item["handle"],
                url=f"{BASE}/communities/{uid}", collections_url=f"{API}/core/communities/{uid}/collections")


def record(item, scope):
    uid = str(UUID(item["uuid"]))
    if not item.get("name") or not item.get("handle"):
        raise ValueError(f"missing identity for {uid}")
    meta = item["metadata"]
    def val(key):
        values = meta.get(key, [])
        return values[0]["value"] if values else None
    return dict(id=uid, title=item["name"], url=f"{BASE}/items/{uid}", handle=item["handle"],
                act_year=val("dc.date.act_year"), act_number=val("dc.identifier.act_number"),
                enactment_date_as_catalogued=val("dc.date.enact_date"), jurisdiction=scope)


def write_rows(path, records):
    with path.open("w", encoding="utf-8") as dest:
        for row in sorted(records, key=lambda row: row["id"]):
            dest.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def act_rows(cid, jurisdiction_name, size, fetch, checkpoint):
    """Resume complete collections. A fresh page zero checks their current size."""
    cache = checkpoint / (cid + ".json") if checkpoint else None
    if cache and cache.is_file():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        live = fetch(BROWSE + "?" + urlencode(dict(scope=cid, size=1, page=0)))["page"]
        rows = saved["records"]
        digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
        if (saved["id"] == cid and saved["records_sha256"] == digest
                and len({r["id"] for r in rows}) == len(rows) == live["totalElements"]):
            return rows, saved["observed_utc"]
    rows = [record(item, jurisdiction_name) for item in pages(BROWSE, "items", size, fetch, scope=cid)]
    observed = datetime.now(timezone.utc).isoformat()
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
        with tempfile.NamedTemporaryFile(mode="w", dir=cache.parent, delete=False, encoding="utf-8") as tmp:
            json.dump(dict(id=cid, observed_utc=observed, records_sha256=digest, records=rows), tmp, ensure_ascii=False)
        os.replace(tmp.name, cache)
    return rows, observed


def sample_rows(cid, jurisdiction_name, limit, fetch):
    params = urlencode(dict(scope=cid, sort="dc.date.issued,DESC", size=limit, page=0))
    result = fetch(API + "/discover/search/objects?" + params)["_embedded"]["searchResult"]
    total = result["page"]["totalElements"]
    items = result.get("_embedded", {}).get("objects", [])
    rows = [record(item["_embedded"]["indexableObject"], jurisdiction_name) for item in items]
    if len(rows) != min(limit, total) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError(f"{jurisdiction_name}: unexpected sample cardinality")
    return rows, total


def collect(destination, scope, size=50, fetch=get_json, checkpoint=None, state_sample_size=0):
    if destination.exists():
        raise FileExistsError(f"choose a new snapshot directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="india-code-", dir=destination.parent))
    try:
        jurisdictions = [jurisdiction(j) for j in pages(TOP, "communities", 100, fetch)]
        if sum(j["title"].upper() == "CENTRAL" for j in jurisdictions) != 1:
            raise ValueError("expected exactly one Central community")
        write_rows(stage / "jurisdictions.jsonl", jurisdictions)
        counts = []
        state_rows = []
        for j in jurisdictions:
            central = j["title"].upper() == "CENTRAL"
            if scope == "central" and not central:
                continue
            matches = [c for c in pages(j["collections_url"], "collections", 50, fetch)
                       if c["name"].strip().casefold() == "acts"]
            if len(matches) != 1:
                raise ValueError(f"{j['title']}: expected one Acts collection, received {len(matches)}")
            cid = str(UUID(matches[0]["uuid"]))
            if not central and state_sample_size:
                rows, total = sample_rows(cid, j["title"], state_sample_size, fetch)
                observed = datetime.now(timezone.utc).isoformat()
            else:
                rows, observed = act_rows(cid, "central" if central else j["title"], size, fetch, checkpoint)
                total = len(rows)
            if central:
                write_rows(stage / "central_acts.jsonl", rows)
            else:
                state_rows.extend(rows)
            counts.append(dict(id=cid, title=j["title"], community_id=j["id"],
                               url=f"{BASE}/collections/{cid}", source_url=BROWSE + "?" +
                               urlencode(dict(scope=cid, size=1)), reported_records=total, observed_utc=observed))
        if scope == "all":
            write_rows(stage / "state_acts.jsonl", state_rows)
        write_rows(stage / "collections.jsonl", counts)
        report = dict(source=BASE, scope=scope, collected_utc=datetime.now(timezone.utc).isoformat(),
                      jurisdictions=len(jurisdictions), enumerated_collections=len(counts),
                      central_records=next(c["reported_records"] for c in counts if c["title"].upper() == "CENTRAL"),
                      state_ut_reported_membership=sum(c["reported_records"] for c in counts if c["title"].upper() != "CENTRAL"),
                      state_ut_act_records=len(state_rows), state_sample_size=state_sample_size, legal_status="unassessed",
                      limitation="An Act collection record identifies a portal item. It supplies no proof of commencement, continuing force, latest consolidation, or national completeness.")
        (stage / "coverage.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        os.rename(stage, destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scope", choices=("central", "all"), default="central")
    parser.add_argument("--output", type=Path, required=True, help="new directory for this acquisition")
    parser.add_argument("--checkpoint", type=Path, help="reuse completed collections from an interrupted capture; each keeps its observation date")
    parser.add_argument("--page-size", type=int, choices=range(1, 101), metavar="1..100", default=50)
    parser.add_argument("--state-sample-size", type=int, choices=range(0, 101), metavar="0..100", default=0,
                        help="take this many items per State/UT by descending portal issue date; zero retrieves all")
    args = parser.parse_args()
    try:
        collect(args.output, args.scope, args.page_size, checkpoint=args.checkpoint, state_sample_size=args.state_sample_size)
    except (OSError, ValueError, KeyError) as err:
        sys.exit(str(err))
