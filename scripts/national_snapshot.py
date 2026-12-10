"""Acquire independent India Code collections and package verifiable public data."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

import india_code as ic


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, path)


def collect(work):
    jurisdictions = [ic.jurisdiction(row) for row in ic.pages(ic.TOP, "communities", 100, ic.get_json)]
    if sum(row["title"].upper() == "CENTRAL" for row in jurisdictions) != 1:
        raise ValueError("The live community roster must identify one Central community")
    save(work / "jurisdictions.json", jurisdictions)

    def one(community):
        receipt = dict(community=community)
        try:
            collections = ic.pages(community["collections_url"], "collections", 50, ic.get_json)
            matches = [c for c in collections if c["name"].strip().casefold() == "acts"]
            if len(matches) != 1:
                raise ValueError(f"Official Acts collections found: {len(matches)}")
            cid = str(UUID(matches[0]["uuid"]))
            jurisdiction = community["title"]
            if jurisdiction.upper() == "CENTRAL":
                jurisdiction = "central"
            records, stamp = ic.act_rows(cid, jurisdiction, 100, ic.get_json, work / "checkpoints")
            receipt.update(status="complete", collection_id=cid, observed_utc=stamp, count=len(records))
        except (OSError, KeyError, TypeError, ValueError) as failure:
            receipt.update(status="failed", reason=str(failure))
        save(work / "results" / (community["id"] + ".json"), receipt)
        print(f"{community['title']}: {receipt['status']} ({receipt.get('count', receipt.get('reason'))})", flush=True)
        return receipt["status"] == "complete"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(one, jurisdictions))
    return 0 if all(results) else 1


def restore(archive, work, source_run):
    """Import a completed India Code capture produced by scripts/india_code.py."""
    if work.exists():
        raise ValueError("Choose a fresh import directory")
    source = archive / "india-code"
    report = json.loads((source / "coverage.json").read_text())
    # The inaugural full-crawl schema predates the sampling option.
    sample_size = report.get("state_sample_size", 0 if "state_ut_records" in report else None)
    if report["scope"] != "all" or sample_size != 0:
        raise ValueError("Source is not a complete national enumeration")
    def load(name):
        return [json.loads(l) for l in (source / name).read_text().splitlines()]
    communities = load("jurisdictions.jsonl")
    collections = {row["community_id"]: row for row in load("collections.jsonl")}
    if (len(communities) != report["jurisdictions"] or len(communities) != report["enumerated_collections"]
            or {c["id"] for c in communities} != set(collections)):
        raise ValueError("Artifact roster and coverage disagree")
    state_records = load("state_acts.jsonl")
    central_records = load("central_acts.jsonl")
    state_membership = sum(c["reported_records"] for c in collections.values() if c["title"].upper() != "CENTRAL")
    state_count = report["state_ut_records"] if "state_ut_records" in report else report["state_ut_act_records"]
    if (len(state_records) != state_count or len(state_records) != state_membership or
            state_membership != report.get("state_ut_reported_membership", state_membership) or
            len(central_records) != report["central_records"]):
        raise ValueError("Artifact aggregate record counts disagree")
    by_jurisdiction = {}
    for row in state_records + central_records:
        by_jurisdiction.setdefault(row["jurisdiction"].casefold(), []).append(row)
    for community in communities:
        collection = collections[community["id"]]
        cid = str(UUID(collection["id"]))
        saved = archive / "collection-checkpoints" / (cid + ".json")
        receipt = json.loads(saved.read_text())
        records = receipt["records"]
        digest = hashlib.sha256(json.dumps(records, ensure_ascii=False).encode()).hexdigest()
        ordered = lambda rows: sorted(rows, key=lambda row: row["id"])
        if (receipt["id"] != cid or receipt["records_sha256"] != digest or
                len(records) != collection["reported_records"] or
                ordered(records) != ordered(by_jurisdiction.pop(community["title"].casefold(), [])) or
                len({row["id"] for row in records}) != len(records)):
            raise ValueError("Artifact checkpoint disagrees with collection " + cid)
        (work / "checkpoints").mkdir(exist_ok=True, parents=True)
        shutil.copyfile(saved, work / "checkpoints" / saved.name)
        save(work / "results" / (community["id"] + ".json"),
             dict(status="complete", collection_id=cid, count=len(records)))
    if by_jurisdiction:
        raise ValueError("Aggregate records outside the declared roster")
    save(work / "provenance.json", dict(source_run=source_run, collected_utc=report["collected_utc"]))
    save(work / "jurisdictions.json", communities)


def publish(work, out, run, repository):
    if not re.fullmatch(r"[0-9]+-[0-9]+", run) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError("Expected a numeric workflow run-attempt and an owner/repository name")
    if out.exists():
        raise ValueError("Choose a fresh publication directory")
    communities = json.loads((work / "jurisdictions.json").read_text())
    if not communities or len({j["id"] for j in communities}) != len(communities):
        raise ValueError("Missing or duplicate entries in community roster")
    directory = out / "india-code" / "runs" / run
    directory.mkdir(parents=True)
    collections = []
    state_rows, central_rows = [], []
    for j in communities:
        summary = dict(id=j["id"], title=j["title"], source_url=j["url"])
        result_path = work / "results" / (j["id"] + ".json")
        result = json.loads(result_path.read_text()) if result_path.exists() else {"status": "unfinished"}
        if result["status"] == "complete":
            cid = str(UUID(result["collection_id"]))
            checkpoint = json.loads((work / "checkpoints" / (cid + ".json")).read_text())
            rows = checkpoint["records"]
            digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
            if (digest != checkpoint["records_sha256"] or cid != checkpoint["id"] or
                    len(rows) != result["count"] or len({r["id"] for r in rows}) != len(rows) or
                    any(r["jurisdiction"].casefold() != j["title"].casefold() for r in rows)):
                raise ValueError("Checkpoint validation failed for " + j["title"])
            central = j["title"].upper() == "CENTRAL"
            (central_rows if central else state_rows).extend(rows)
            path = directory / "collections" / (cid + ".jsonl")
            path.parent.mkdir(exist_ok=True)
            ic.write_rows(path, rows)
            summary.update(collection_id=cid, source_url=f"{ic.BASE}/collections/{cid}",
                           count=len(rows), records=path.relative_to(directory).as_posix(),
                           observed_utc=checkpoint["observed_utc"])
        elif "reason" in result:
            summary["reason"] = result["reason"]
        summary["status"] = result["status"]
        collections.append(summary)
    ic.write_rows(directory / "jurisdictions.jsonl", communities)
    ic.write_rows(directory / "collections.jsonl", collections)
    ic.write_rows(directory / "state_acts.jsonl", state_rows)
    ic.write_rows(directory / "central_acts.jsonl", central_rows)
    complete_count = sum(c["status"] == "complete" for c in collections)
    full = complete_count == len(communities)
    base = f"https://raw.githubusercontent.com/{repository}/source-snapshots/india-code/runs/{run}/"
    report = dict(run=run, complete=full, jurisdictions_expected=len(communities),
                  completed_collections=complete_count,
                  state_ut_collections_complete=sum(c["status"] == "complete" and c["title"].upper() != "CENTRAL" for c in collections),
                  central_records=len(central_rows), state_ut_membership_records=len(state_rows),
                  state_ut_unique_item_ids=len({r["id"] for r in state_rows}),
                  definition="A complete collection contains all unique items across its validated portal pages. Per-collection observation dates are in collections.jsonl. Legal status and consolidation require separate assessment.",
                  urls={name: base + name for name in ("state_acts.jsonl", "central_acts.jsonl", "collections.jsonl", "jurisdictions.jsonl", "coverage.json")})
    if (work / "provenance.json").exists():
        report["original_capture"] = json.loads((work / "provenance.json").read_text())
    save(directory / "coverage.json", report)
    save(out / "india-code" / "latest-attempt.json", report)
    if full:
        save(out / "india-code" / "latest-complete.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("collect")
    fetch.add_argument("work", type=Path)
    reuse = commands.add_parser("restore")
    reuse.add_argument("archive", type=Path)
    reuse.add_argument("work", type=Path)
    reuse.add_argument("--source-run", required=True)
    pack = commands.add_parser("publish")
    pack.add_argument("work", type=Path)
    pack.add_argument("out", type=Path)
    pack.add_argument("--run", required=True)
    pack.add_argument("--repository", required=True)
    args = parser.parse_args()
    if args.command == "collect":
        return collect(args.work)
    if args.command == "restore":
        restore(args.archive, args.work, args.source_run)
        return 0
    report = publish(args.work, args.out, args.run, args.repository)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
