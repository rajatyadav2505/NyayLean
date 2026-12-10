"""Recheck two Central Act captures and join verified renditions by item, ORIGINAL member and bytes."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import UUID

if __package__:
    from .act_run_receipt import checked_summary
    from .act_texts import key_for
    from .state_act_receipts import api, digest, materialize
    from .state_act_selection import jsonl, read_rows
else:
    from act_run_receipt import checked_summary
    from act_texts import key_for
    from state_act_receipts import api, digest, materialize
    from state_act_selection import jsonl, read_rows

RUNS = (48506179840, 48509563181)
PARTS = 12
CENTRAL = Path(__file__).resolve().parents[1] / "data/india_code/central_acts.jsonl"


def read(path):
    return json.loads(path.read_bytes())


def require(flag, detail):
    if not flag:
        raise ValueError(detail)


def capture(folder, expected, part, inventory_hash):
    summary = read(folder / "summary.json")
    checked_summary(summary)
    require(summary["inventory_sha256"] == inventory_hash and summary["part"] == f"{part}/{PARTS}" and
            summary["attempted_records"] == len(expected), "wrong inventory, part or source denominator")
    result = {}
    counted = Counter()
    pdf_objects, text_objects, publisher_digests = {}, {}, {}
    paths = {p.stem for area in ("records", "failures") for p in (folder / area).glob("*.json")}
    require(paths == {key_for(row["id"]) for row in expected}, "missing or extra stored item receipt")
    for row in expected:
        key = key_for(row["id"]) + ".json"
        record = read(folder / "records" / key) if (folder / "records" / key).exists() else {}
        failure = read(folder / "failures" / key) if (folder / "failures" / key).exists() else {}
        for item in (record, failure):
            if item:
                src = item["source"]
                require(all(src.get(k) == v for k, v in row.items()) and not (src.keys() - row.keys() - {"gazette_edition"}),
                        f"item {row['id']}: differs from captured inventory")
        require(bool(record) == (failure.get("stage") != "pdf"), "record and failure stages disagree")
        if failure:
            require(failure.get("stage") in {"pdf", "text"} and failure.get("error"), "missing failure explanation")
            counted[failure["stage"] + "_failures"] += 1
            if failure.get("category") == "empty_source_listing":
                counted["records_with_empty_source_listing"] += 1
        status = record.get("status", "failed")
        require(status in {"downloaded", "partial", "failed"}, "unknown Act acquisition status")
        counted[status] += 1
        docs = []
        for item in record.get("attachments", []):
            sha = item["sha256"]
            require(re.fullmatch(r"[0-9a-f]{64}", sha), "invalid PDF SHA-256")
            receipt = read(folder / "editions" / key_for(item["url"]) / (sha + ".json"))
            require(all(receipt[k] == item[k] for k in ("url", "sha256", "bytes", "verification")), "edition receipt mismatch")
            if sha not in pdf_objects:
                file = folder / "pdf" / (sha + ".pdf")
                require(digest(file) == sha, "PDF bytes differ from SHA-256")
                pdf_objects[sha] = file.stat().st_size
            require(pdf_objects[sha] == item["bytes"], "wrong PDF length")
            source = item.get("original_url") or item["url"]
            match = re.fullmatch(r"https://indiacode\.gov\.in/server/api/core/bitstreams/([\da-f-]{36})/content", source)
            doc = {k: item[k] for k in ("url", "bytes", "sha256", "verification")}
            doc["original_url"] = source
            if match:
                doc["bitstream"] = str(UUID(match[1]))
            if item.get("source_metadata", {}).get("checksum"):
                doc["publisher_checksum"] = item["source_metadata"]["checksum"]
            if doc["verification"] == "publisher_checksum":
                check = doc["publisher_checksum"]
                algorithm = check["checkSumAlgorithm"].lower().replace("-", "")
                if (sha, algorithm) not in publisher_digests:
                    with (folder / "pdf" / (sha + ".pdf")).open("rb") as stream:
                        publisher_digests[sha, algorithm] = hashlib.file_digest(stream, algorithm).hexdigest()
                require(publisher_digests[sha, algorithm] == check["value"].lower(), "publisher checksum misclassified")
            text = folder / "text" / (sha + ".txt")
            if text.is_file():
                if sha not in text_objects:
                    data = read(text.with_suffix(".json"))
                    require(data["pdf_sha256"] == sha and digest(text) == data["text_sha256"], "text bytes differ from receipt")
                    text_objects[sha] = (data["text_sha256"], text.stat().st_size)
                doc["text_sha256"], doc["text_bytes"] = text_objects[sha]
            elif failure.get("stage") != "text":
                # Old runs reported one extraction error for an entire item after its
                # first unsuccessful attachment. Every missing text needs that receipt.
                raise ValueError(f"missing text object for {row['id']}")
            docs.append(doc)
        require(bool(docs) == bool(record), "acquired item has no PDF attachment")
        result[row["id"]] = {"outcome": status, "attachments": docs,
                             **({"unresolved_originals": record["unresolved_originals"]} if record.get("unresolved_originals") else {}),
                             **({"failure_stage": failure["stage"], "failure_category": failure.get("category"),
                                 "failure_message_excerpt": failure["error"][:720],
                                 "full_failure_message_sha256": hashlib.sha256(failure["error"].encode()).hexdigest()} if failure else {})}
    require(counted["downloaded"] == summary["downloaded_records"] + summary["cached_records"]
            and counted["partial"] == summary["partially_downloaded_records"], "acquired counts disagree with receipts")
    for field in ("pdf_failures", "text_failures", "records_with_empty_source_listing"):
        if field in summary:
            require(counted[field] == summary[field], f"{field} differs from receipts")
    require(len(pdf_objects) == summary["unique_pdfs_in_cache"] and sum(pdf_objects.values()) == summary["pdf_bytes_in_cache"],
            "PDF count/bytes differ from source summary")
    require(len(text_objects) == summary["texts_in_cache"] and sum(n for _, n in text_objects.values()) == summary["text_bytes_in_cache"],
            "text count/bytes differ from source summary")
    return result


def joined(inventory, captures):
    pdfs, texts, associations, originals = {}, {}, set(), set()
    counts = Counter()
    rows = []
    for item in inventory:
        identifier = item["id"]
        runs = {str(run): obs[identifier] for run, obs in captures.items() if identifier in obs}
        docs = [doc for obs in runs.values() for doc in obs["attachments"]]
        if docs:
            counts["acts_with_verified_pdf"] += 1
        elif len(runs) == len(captures):
            counts["acts_checked_twice_without_verified_pdf"] += 1
        else:
            counts["acts_without_pdf_and_pending_or_unavailable_evidence"] += 1
        if any(d.get("text_sha256") for d in docs):
            counts["acts_with_verified_pdf_and_text"] += 1
        if any(obs["outcome"] == "downloaded" for obs in runs.values()):
            counts["acts_with_a_complete_retrieval_receipt"] += 1
        for doc in docs:
            sha = doc["sha256"]
            require(pdfs.setdefault(sha, doc["bytes"]) == doc["bytes"], "one PDF hash has two lengths")
            associations.add((identifier, doc["original_url"], sha))
            if doc.get("bitstream"):
                originals.add((identifier, doc["bitstream"]))
            if doc.get("text_sha256"):
                require(texts.setdefault(doc["text_sha256"], doc["text_bytes"]) == doc["text_bytes"], "one text hash has two lengths")
        rows.append({"item": identifier, "title": item["title"], "source": item["url"], "runs": runs})
    counts.update(unique_verified_pdf_objects=len(pdfs), distinct_verified_pdf_bytes=sum(pdfs.values()),
                  distinct_derived_text_objects=len(texts), distinct_derived_text_bytes=sum(texts.values()),
                  unique_item_source_pdf_associations=len(associations), verified_item_dspace_bitstream_pairs=len(originals))
    return rows, dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    base = f"repos/{repo}/actions"
    workflow = api(f"{base}/workflows/source-documents.yml")["id"]
    inventory = read_rows(CENTRAL)
    ihash = digest(CENTRAL)
    captures, evidence = {}, []
    for run_id in RUNS:
        run = api(f"{base}/runs/{run_id}")
        require(run["id"] == run_id and run["workflow_id"] == workflow and run["head_branch"] == "main" and
                all(run[k]["full_name"] == repo for k in ("repository", "head_repository")) and
                run["event"] in {"push", "workflow_dispatch"}, "unexpected source run")
        pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", f"{base}/runs/{run_id}/artifacts?per_page=100"]))
        archives = {}
        for page in pages:
            for item in page["artifacts"]:
                match = re.fullmatch(r"official-central-acts-(\d+)-of-12", item["name"])
                if match:
                    index = int(match[1])
                    require(1 <= index <= PARTS and index not in archives and item["workflow_run"]["id"] == run_id,
                            "invalid or duplicate named artifact")
                    archives[index] = item
        acts, source_parts = {}, []
        for part in range(1, PARTS + 1):
            if part not in archives:
                source_parts.append({"part": part, "status": "no_audited_artifact"})
                continue
            artifact = archives[part]
            with tempfile.TemporaryDirectory() as temp:
                dest = Path(temp)
                materialize(repo, artifact, dest)
                observed = capture(dest, inventory[part - 1::PARTS], part, ihash)
            require(not (acts.keys() & observed.keys()), "overlapping item IDs")
            acts.update(observed)
            source_parts.append(dict(part=part, status="reconciled", record_count=len(observed), archive_sha256=artifact["digest"],
                                     artifact_id=artifact["id"], url=f"https://github.com/{repo}/actions/runs/{run_id}/artifacts/{artifact['id']}"))
        captures[run_id] = acts
        evidence.append(dict(run=run_id, attempt=run["run_attempt"], source_sha=run["head_sha"],
                             source_status=run["status"], conclusion=run.get("conclusion"), shards=source_parts))
    rows, counts = joined(inventory, captures)
    content = jsonl(rows)
    ledger_digest = hashlib.sha256(content).hexdigest()
    fingerprint = hashlib.sha256(json.dumps([ihash, ledger_digest, evidence], sort_keys=True).encode()).hexdigest()
    summary = dict(receipt_sha256=fingerprint, outcomes_sha256=ledger_digest, inventory_sha256=ihash,
                   inventory_items=len(inventory), verified_artifacts=sum(s["status"] == "reconciled" for r in evidence for s in r["shards"]),
                   **counts, runs=evidence, notes=[
                       "Union of item and byte identities captured in the two government-portal document runs. Counts exclude quarantined, unverified files. Repeated retrieval or OCR of the same PDF does not create another PDF.",
                       "ORIGINAL member URL, source checksum and per-rendition verification are retained. Publisher-checksum originals, independently verified official renditions and Gazette editions remain distinguishable.",
                       "An absent shard contributes no positive or negative document finding. A partial or fully retrieved item describes this capture; enactment, consolidation and force require separate review."])
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "coverage.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (args.output / "outcomes.jsonl").write_bytes(content)
    print(json.dumps({k: v for k, v in summary.items() if k not in {"runs", "notes"}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
