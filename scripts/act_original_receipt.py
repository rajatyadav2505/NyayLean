"""Verify national publisher-original workflow ledgers and retain their per-Act coverage."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
REPO = "rajatyadav2505/NyayLean"
COUNTS = ("all_originals_verified", "some_originals_verified", "no_original_verified", "source_errors")


def normalized_job(job, logs):
    pieces, summary = {}, None
    for line in logs.splitlines():
        content = line.partition(" ")[2].strip()
        if content.startswith("NYAYLEAN_ORIGINAL_LEDGER "):
            _, seq, data = content.split(" ", 2)
            if int(seq) in pieces:
                raise ValueError("Duplicate shard ledger chunk")
            pieces[int(seq)] = data
        if content.startswith("NYAYLEAN_ORIGINAL_SUMMARY "):
            summary = json.loads(content.partition(" ")[2])
    if not summary:
        return {"id": job["id"], "name": job["name"], "conclusion": job["conclusion"], "summary": None}
    if sorted(pieces) != list(range(len(pieces))) or not pieces:
        raise ValueError("Shard ledger stream is incomplete")
    compressed = base64.b64decode("".join(pieces[i] for i in range(len(pieces))), validate=True)
    ledger = gzip.decompress(compressed)
    if hashlib.sha256(ledger).hexdigest() != summary["ledger_sha256"]:
        raise ValueError("Shard ledger SHA-256 mismatch")
    return {**{key: job[key] for key in ("id", "name", "conclusion")}, "summary": summary,
            "rows": [json.loads(line) for line in ledger.splitlines()]}


def assemble(run, jobs, artifacts, inventory_bytes):
    source_hash = hashlib.sha256(inventory_bytes).hexdigest()
    inventory = [json.loads(line) for line in inventory_bytes.splitlines()]
    records, hashes, text_hashes, statuses, outcomes, shards = {}, {}, {}, Counter(), Counter(), []
    by_name = {a["name"]: a for a in artifacts}
    base = f"https://github.com/{REPO}/actions/runs/{run}"
    for job in jobs:
        s = job.get("summary")
        if not s:
            continue
        part = int(s["part"].split("/")[0])
        if not (s["part"] == f"{part}/12" and 1 <= part <= 12 and
                s["inventory_sha256"] == source_hash and s["attempted_acts"] == len(job["rows"])):
            raise ValueError("Shard metadata mismatch")
        expected = {row["id"] for row in inventory[part-1::12]}
        if set(r["item"] for r in job["rows"]) != expected or len(expected) != len(job["rows"]):
            raise ValueError("Missing or unexpected source item in shard")
        for row in job["rows"]:
            item = row["item"]
            if item in records or str(UUID(item)) != item:
                raise ValueError("Duplicate or invalid inventory ID")
            records[item] = row
            docs = row["listed"]
            verified = [d for d in docs if d["status"] == "publisher_original_verified"]
            if row["source_error"]:
                outcomes["source_errors"] += 1
            elif verified and len(verified) == len(docs):
                outcomes["all_originals_verified"] += 1
            elif verified:
                outcomes["some_originals_verified"] += 1
            else:
                outcomes["no_original_verified"] += 1
            for doc in docs:
                if str(UUID(doc["bitstream"])) != doc["bitstream"]:
                    raise ValueError("Invalid government bitstream ID")
                statuses[doc["status"]] += 1
            for doc in verified:
                sha = doc["sha256"]
                if not (re.fullmatch("[0-9a-f]{64}", sha) and re.fullmatch("[0-9a-f]{32}", doc["publisher_md5"])
                        and doc["bytes"] > 0 and hashes.get(sha, doc["bytes"]) == doc["bytes"]):
                    raise ValueError("Invalid verified PDF digest or count")
                obj, path = doc["mirror_object"], PurePosixPath(doc["mirror_path"])
                if (path.parts[:1] != ("central",) or ".." in path.parts
                        or path.name.casefold() != doc["filename"].casefold()
                        or not (obj == {"lfs_sha256": sha} or
                                set(obj) == {"git_blob_sha1"} and re.fullmatch("[0-9a-f]{40}", obj["git_blob_sha1"]))):
                    raise ValueError("Invalid pinned mirror identity in a verified receipt")
                hashes[sha] = doc["bytes"]
                if "text_sha256" in doc:
                    if not re.fullmatch("[a-f0-9]{64}", doc["text_sha256"]):
                        raise ValueError("Invalid text digest")
                    text_hashes[sha] = doc["text_sha256"]
        name = f"verified-originals-shard-{part}"
        if name not in by_name:
            raise ValueError(f"Expected one original source artifact for shard {part}")
        a = by_name[name]
        if a["workflow_run"]["id"] != run or not re.fullmatch(r"sha256:[0-9a-f]{64}", a["digest"]):
            raise ValueError("Wrong artifact origin")
        shards.append({"part": s["part"], "job_url": f"{base}/job/{job['id']}", "job_conclusion": job["conclusion"],
                       "artifact_url": f"{base}/artifacts/{a['id']}", "artifact_expires_at": a["expires_at"],
                       "artifact_zip_sha256": a["digest"].split(":")[1], "summary": s})
    for name in COUNTS:
        if sum(shard["summary"][name] for shard in shards) != outcomes[name]:
            raise ValueError("Per-record and reported counts differ")
    heads = {a["workflow_run"]["head_sha"] for a in artifacts}
    if len(heads) != 1 or not shards:
        raise ValueError("Expected one source commit with returned shard evidence")
    ledger = "".join(json.dumps(records[row["id"]], ensure_ascii=False, separators=(",", ":")) + "\n"
                     for row in inventory if row["id"] in records).encode()
    return {"run_id": run, "run_url": base, "commit": next(iter(heads)), "inventory_sha256": source_hash,
            "coverage": {"inventory_acts": len(inventory), "reported_acts": len(records), "unreported_acts": len(inventory)-len(records),
                         **{k: outcomes[k] for k in COUNTS},
                         "acts_with_verified_original": outcomes[COUNTS[0]] + outcomes[COUNTS[1]],
                         "distinct_verified_pdfs": len(hashes), "distinct_verified_pdf_bytes": sum(hashes.values()),
                         "distinct_pdfs_with_native_text": len(text_hashes), "attachment_outcomes": dict(statuses)},
            "ledger_sha256": hashlib.sha256(ledger).hexdigest(),
            "interpretation": "Original status means the downloaded bytes matched the government's ORIGINAL attachment size and MD5 and the pinned public mirror object's Git LFS SHA-256 or ordinary Git blob SHA-1. Each PDF also carries an independently computed SHA-256. Match receipts establish edition identity. Read the corresponding source and provisions to assess legal effect.",
            "shards": sorted(shards, key=lambda row: int(row["part"].split("/")[0]))}, ledger


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=int)
    p.add_argument("--observations", type=Path, help="offline directory with jobs.json, artifacts.json and JOB_ID.log")
    p.add_argument("--inventory", type=Path, default=ROOT / "data/india_code/central_acts.jsonl")
    p.add_argument("--output", type=Path, default=ROOT / "data/act_texts/runs")
    a = p.parse_args()
    def api(tail):
        return subprocess.run(["gh", "api", f"repos/{REPO}/actions/" + tail], check=True,
                              capture_output=True).stdout.decode()
    if a.observations:
        jobs = json.loads((a.observations / "jobs.json").read_bytes())
        artifacts = json.loads((a.observations / "artifacts.json").read_bytes())
    else:
        jobs = json.loads(api(f"runs/{a.run}/jobs?per_page=100"))["jobs"]
        artifacts = json.loads(api(f"runs/{a.run}/artifacts?per_page=100"))["artifacts"]
    parsed = []
    for job in jobs:
        if job["status"] != "completed":
            raise ValueError("Wait for the run to complete")
        if job.get("conclusion") == "skipped":
            continue
        logs = ((a.observations / f"{job['id']}.log").read_text() if a.observations
                else api(f"jobs/{job['id']}/logs"))
        parsed.append(normalized_job(job, logs))
    document, ledger = assemble(a.run, parsed, artifacts, a.inventory.read_bytes())
    a.output.mkdir(exist_ok=True, parents=True)
    (a.output / f"{a.run}.originals.jsonl").write_bytes(ledger)
    (a.output / f"{a.run}.json").write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
