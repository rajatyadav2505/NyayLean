"""Build a retained coverage receipt from one official NyayLean acquisition run."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "rajatyadav2505/NyayLean"
FIELDS = ("attempted_records", "downloaded_records", "cached_records", "partially_downloaded_records",
          "pdf_failures", "text_failures", "unique_pdfs_in_cache", "texts_in_cache", "pdf_bytes_in_cache",
          "text_bytes_in_cache", "records_with_empty_source_listing", "review_only_pdf_objects", "review_only_pdf_bytes")

FAILED_ID = re.compile(r"^\S+\s+([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}): ")


def checked_summary(summary):
    if not summary:
        return None
    required = FIELDS[:10]
    if any(type(summary.get(key)) is not int or summary[key] < 0 for key in required):
        raise ValueError("Invalid shard count")
    if sum(summary[k] for k in FIELDS[1:5]) != summary["attempted_records"]:
        raise ValueError("Act outcome counts do not reconcile")
    if not re.fullmatch("[0-9a-f]{64}", summary["inventory_sha256"]):
        raise ValueError("Invalid inventory SHA-256")
    return {**{k: summary[k] for k in FIELDS if k in summary},
            "attachment_checks": summary["attachment_checks"], "inventory_sha256": summary["inventory_sha256"]}


def manifest(observations, inventory):
    run = observations["run_id"]
    base = f"https://github.com/{REPO}/actions/runs/{run}"
    old_hash = hashlib.sha256(inventory).hexdigest()
    expected = len(inventory.splitlines())
    by_name = {a["name"]: a for a in observations["artifacts"]}
    shards, selected, head = [], None, set()
    for job in observations["jobs"]:
        match = re.fullmatch(r"Central Acts · shard ([1-9][0-9]*)/12", job["name"])
        if not match and job["name"] != "documents":
            continue
        index = int(match[1]) if match else None
        name = f"official-central-acts-{index}-of-12" if index else "official-source-receipts"
        summary = checked_summary(job.get("summary"))
        if index and summary:
            count = len(inventory.splitlines()[index-1::12])
            if index > 12 or summary["inventory_sha256"] != old_hash or summary["attempted_records"] != count:
                raise ValueError(f"Shard {index} inventory hash or denominator differs")
        record = {"job_id": job["id"], "job_url": f"{base}/job/{job['id']}",
                  "job_conclusion": job.get("conclusion"), "summary": summary}
        if index:
            record["shard"] = index
            if summary:
                expected_ids = {json.loads(line)["id"] for line in inventory.splitlines()[index-1::12]}
                failed = set(job["zero_verified_pdf_item_ids"])
                if not failed <= expected_ids or len(failed) != summary["pdf_failures"]:
                    raise ValueError("Per-Act failures do not match the shard summary")
                record["zero_verified_pdf_item_ids"] = sorted(failed)
        if a := by_name.get(name):
            ref = a["workflow_run"]
            if (ref["id"] != run or ref["head_branch"] != "main" or not re.fullmatch("[0-9a-f]{40}", ref["head_sha"])
                    or not re.fullmatch(r"sha256:[0-9a-f]{64}", a["digest"])):
                raise ValueError("Unexpected artifact provenance")
            head.add(ref["head_sha"])
            record["artifact"] = {"id": a["id"], "url": f"{base}/artifacts/{a['id']}", "name": a["name"],
                                  "zip_bytes": a["size_in_bytes"], "zip_sha256": a["digest"].split(":")[1],
                                  "created_at": a["created_at"], "expires_at": a["expires_at"]}
        if index:
            shards.append(record)
        else:
            selected = record
    shards.sort(key=lambda row: row["shard"])
    if len(head) != 1 or len(set(row["shard"] for row in shards)) != len(shards):
        raise ValueError("Expected one source commit and distinct shards")
    summaries = [r["summary"] for r in shards if r["summary"]]
    counts = {k: sum(r[k] for r in summaries) for k in FIELDS if summaries and all(k in r for r in summaries)}
    coverage = {"central_inventory_records": expected, "reported_shards": len(summaries), "expected_shards": 12,
                "attempted_acts": counts.get("attempted_records", 0),
                "acts_with_verified_pdf": sum(counts.get(k, 0) for k in FIELDS[1:4]),
                "acts_reported_complete": counts.get("cached_records", 0) + counts.get("downloaded_records", 0),
                "acts_partially_acquired": counts.get("partially_downloaded_records", 0),
                "acts_without_verified_pdf": counts.get("pdf_failures", 0),
                "acts_without_reported_outcome": expected - counts.get("attempted_records", 0),
                "summed_shard_counts": counts}
    return {"schema_version": 1, "run_id": run, "run_url": base, "commit": next(iter(head)),
            "scope": "Central Acts at the pinned India Code inventory SHA-256. Selected editions are counted separately.",
            "inventory_sha256": old_hash, "coverage": coverage,
            "interpretation": "A verified PDF is a source acquisition. A complete Act record may use a reviewed alternative Gazette edition. Shard object counts are summed and may include the same hash in different shards. Review-only PDFs are outside verified counts. Temporary ZIP downloads may expire.",
            "selected_documents": selected, "central_shards": shards}


def from_github(run):
    def api(url, raw=False):
        result = subprocess.run(["gh", "api", f"repos/{REPO}/actions/{url}"], check=True, capture_output=True)
        return result.stdout.decode() if raw else json.loads(result.stdout)
    jobs = api(f"runs/{run}/jobs?per_page=100")["jobs"]
    artifacts = api(f"runs/{run}/artifacts?per_page=100")["artifacts"]
    collected = []
    for job in jobs:
        if job["status"] != "completed":
            raise ValueError("Wait for all jobs to finish before freezing a run receipt")
        row = {k: job[k] for k in ("id", "name", "conclusion")}
        if job["conclusion"] != "skipped" and (job["name"].startswith("Central Acts") or job["name"] == "documents"):
            lines = api(f"jobs/{job['id']}/logs", raw=True).splitlines()
            row["zero_verified_pdf_item_ids"] = sorted({match[1] for line in lines if (match := FAILED_ID.match(line))})
            for line in lines:
                content = line.partition(" ")[2].strip()
                if content.startswith('{"') and '"attempted_records"' in content:
                    row["summary"] = json.loads(content)
        collected.append(row)
    return {"run_id": run, "artifacts": artifacts, "jobs": collected}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=int)
    p.add_argument("--observations", type=Path, help="local export of run_id, artifacts, jobs and logged summaries")
    p.add_argument("--inventory", type=Path, default=ROOT / "data/india_code/central_acts.jsonl")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    obs = json.loads(args.observations.read_bytes()) if args.observations else from_github(args.run)
    if obs["run_id"] != args.run:
        p.error("run ID mismatch")
    document = manifest(obs, args.inventory.read_bytes())
    output = args.output or ROOT / "data/act_texts/runs" / f"{args.run}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    output.write_text(data, encoding="utf-8")


if __name__ == "__main__":
    main()
