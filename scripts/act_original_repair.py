"""Recheck at most 20 documented transient government listing failures from a publisher-original run."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from act_original_receipt import REPO, assemble
from act_mirror import MirrorRedirect
from act_mirror_corpus import check_act, mirror_index
from act_texts import AGENT, ROOT, OfficialRedirect, save_json
from state_act_receipts import api, materialize

TRANSIENT = re.compile(r"timed? ?out|timeout|temporar|reset by peer|remote end closed|connection refused|"
                       r"HTTP Error (?:408|429|500|502|503|504)\b", re.I)


def archived_shards(run, jobs, artifacts):
    by_name = {}
    for artifact in artifacts:
        name = artifact["name"]
        origin = artifact["workflow_run"]
        if origin["id"] != run["id"] or origin["head_sha"] != run["head_sha"] or name in by_name:
            raise ValueError("Shard artifact origin or name is ambiguous")
        by_name[name] = artifact
    shards = []
    for job in jobs:
        match = re.fullmatch(r"Verify shard ([1-9]|1[0-2]) of 12", job["name"])
        if not match or job["conclusion"] == "skipped":
            continue
        part = match[1]
        name = f"verified-originals-shard-{part}"
        if job["status"] != "completed" or name not in by_name:
            raise ValueError(f"Missing completed shard or original receipt archive: {part}/12")
        with tempfile.TemporaryDirectory() as workdir:
            folder = Path(workdir)
            materialize(REPO, by_name[name], folder)
            summary = json.loads((folder / "summary.json").read_bytes())
            ledger = (folder / "originals.jsonl").read_bytes()
        if summary["part"] != f"{part}/12" or hashlib.sha256(ledger).hexdigest() != summary["ledger_sha256"]:
            raise ValueError(f"Shard {part}/12 receipt or ledger SHA-256 mismatch")
        shards.append({**job, "summary": summary, "rows": [json.loads(line) for line in ledger.splitlines()]})
    return shards


def source_receipts(run, inventory):
    path = f"repos/{REPO}/actions/runs/{run}"
    info = api(path)
    if (info["id"] != run or info["head_repository"]["full_name"] != REPO or info["head_branch"] != "main"
            or info["path"] != ".github/workflows/verify-original-corpus.yml" or info["status"] != "completed"):
        raise ValueError("Expected a completed official original-corpus run on main")
    saved = ROOT / "data/act_texts/runs"
    summary_file, ledger_file = saved / f"{run}.json", saved / f"{run}.originals.jsonl"
    if summary_file.is_file() or ledger_file.is_file():
        summary, ledger = json.loads(summary_file.read_bytes()), ledger_file.read_bytes()
        rows = [json.loads(line) for line in ledger.splitlines()]
        current_ids = [json.loads(line)["id"] for line in inventory.splitlines()]
        if (summary["run_id"] != run or summary["commit"] != info["head_sha"]
                or summary["inventory_sha256"] != hashlib.sha256(inventory).hexdigest()
                or summary["ledger_sha256"] != hashlib.sha256(ledger).hexdigest()
                or [row["item"] for row in rows] != current_ids or summary["coverage"]["unreported_acts"]):
            raise ValueError("Published evidence differs from the completed source run or inventory")
        return summary, rows
    jobs = api(path + "/jobs?per_page=100")["jobs"]
    artifacts = api(path + "/artifacts?per_page=100")["artifacts"]
    parsed = archived_shards(info, jobs, artifacts)
    summary, ledger = assemble(run, parsed, artifacts, inventory)
    if summary["coverage"]["unreported_acts"]:
        raise ValueError("The source run does not cover all current inventory items")
    return summary, [json.loads(line) for line in ledger.splitlines()]


def select_gaps(records):
    selected = [row for row in records if row.get("source_error") and TRANSIENT.search(row["source_error"])]
    if len(selected) > 20:
        raise ValueError("More than 20 source listings failed transiently; inspect before a wider retry")
    if any(row["listed"] for row in selected):
        raise ValueError("A listing failure unexpectedly contains attachments")
    return selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("source_run", type=int)
    a = p.parse_args()
    inv = (ROOT / "data/india_code/central_acts.jsonl").read_bytes()
    inventory = {row["id"]: row for row in (json.loads(line) for line in inv.splitlines())}
    parent, records = source_receipts(a.source_run, inv)
    selected = select_gaps(records)
    dest = a.destination
    dest.mkdir(exist_ok=True, parents=True)
    import os
    run_id = int(os.environ["GITHUB_RUN_ID"])
    root = {"run_id": run_id, "run_url": f"https://github.com/{REPO}/actions/runs/{run_id}",
            "source_run": a.source_run, "source_ledger_sha256": parent["ledger_sha256"],
            "inventory_sha256": hashlib.sha256(inv).hexdigest(), "records": []}
    if selected:
        def opener(rules):
            client = build_opener(rules)
            def fetch(url):
                for retry in range(3):
                    try:
                        return client.open(Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"}), timeout=75)
                    except (OSError, HTTPError, URLError) as exc:
                        if retry == 2 or not TRANSIENT.search(str(exc)):
                            raise
                        sleep(2 ** (retry+1))
            return fetch
        official, mirror = opener(OfficialRedirect()), opener(MirrorRedirect())
        index, _ = mirror_index(mirror)
        exe = shutil.which("pdftotext")
        if not exe:
            raise ValueError("pdftotext is required")
        for old in selected:
            for attempt in range(1, 4):
                row = check_act(inventory[old["item"]], dest, index, official, mirror, exe)
                if not row["source_error"] or not TRANSIENT.search(row["source_error"]) or attempt == 3:
                    break
                sleep(3*attempt)
            root["records"].append({"previous_source_error": old["source_error"], "attempts": attempt, "item": row["item"],
                                     "result": row})
    save_json(dest / "repair.json", root)
    raw = (dest / "repair.json").read_bytes()
    print("NYAYLEAN_ORIGINAL_REPAIR " + base64.b64encode(gzip.compress(raw, mtime=0)).decode())
    print("NYAYLEAN_ORIGINAL_REPAIR_SHA256 " + hashlib.sha256(raw).hexdigest())
    return int(any(row["result"]["source_error"] or any(doc.get("errors") or doc.get("text_error")
                   for doc in row["result"]["listed"]) for row in root["records"]))


if __name__ == "__main__":
    raise SystemExit(main())
