"""Reconcile source-bound Act IDs, attachment receipts and distinct PDF hashes."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read_lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def group_records(records, key):
    grouped = {r[key]: r for r in records}
    if len(grouped) != len(records):
        raise ValueError("Duplicate Act ID")
    return grouped


def report(inventory, sha, manifests, originals, publisher_manifest, audited_rows=None, repairs=None, retained=None,
           alternates=()):
    ids = set(inventory)
    inputs = {}
    sets = {}
    for m in manifests:
        if m["inventory_sha256"] != sha:
            raise ValueError("Rendition inventory digest mismatch")
        key = str(m["run_id"])
        verified, observed = set(), set()
        for shard in m["central_shards"]:
            if not shard["summary"]:
                continue
            source_ids = set(list(inventory)[shard["shard"]-1::12])
            failed = set(shard["zero_verified_pdf_item_ids"])
            if not failed <= source_ids or len(failed) != shard["summary"]["pdf_failures"]:
                raise ValueError("Invalid acquisition failure set")
            observed.update(source_ids)
            verified.update(source_ids - failed)
        if len(verified) != m["coverage"]["acts_with_verified_pdf"]:
            raise ValueError("Rendition Act counts disagree")
        sets[key] = verified
        inputs[key] = {"kind": "official_renditions", "run_url": m["run_url"], "reported_acts": len(observed),
                       "acts_with_verified_pdf": len(verified)}
    pkey = str(publisher_manifest["run_id"])
    if publisher_manifest["inventory_sha256"] != sha or not set(originals) <= ids:
        raise ValueError("Publisher inventory mismatch")
    original_ids = {act for act, row in originals.items() if any(d["status"] == "publisher_original_verified" for d in row["listed"])}
    if len(original_ids) != publisher_manifest["coverage"]["acts_with_verified_original"]:
        raise ValueError("Publisher-original Act counts disagree")
    sets[pkey] = original_ids
    inputs[pkey] = {"kind": "publisher_originals", "run_url": publisher_manifest["run_url"],
                    "reported_acts": len(originals), "acts_with_verified_pdf": len(original_ids)}
    originals = dict(originals)
    listing_run = {act: pkey for act in originals}
    if repairs:
        if (repairs["source_run"] != publisher_manifest["run_id"] or repairs["inventory_sha256"] != sha
                or repairs["source_ledger_sha256"] != publisher_manifest["ledger_sha256"]):
            raise ValueError("Transient repair receipt identifies a different source ledger")
        repair_key = str(repairs["run_id"])
        sets[repair_key] = set()
        for repair in repairs["records"]:
            act, current = repair["item"], repair["result"]
            if (act not in originals or current["item"] != act or originals[act]["listed"]
                    or originals[act]["source_error"] != repair["previous_source_error"]):
                raise ValueError("Transient repair does not correspond to its original source failure")
            if current["source_error"]:
                continue
            originals[act] = current
            listing_run[act] = repair_key
            if any(doc["status"] == "publisher_original_verified" for doc in current["listed"]):
                sets[repair_key].add(act)
        inputs[repair_key] = {"kind": "publisher_original_repair", "run_url": repairs["run_url"],
                              "reported_acts": len(repairs["records"]), "acts_with_verified_pdf": len(sets[repair_key])}
    pdfs, references, text_sources = {}, Counter(), set()
    per_act = {}
    def count_doc(source, digest, size, text_digest):
        if not re.fullmatch(r"[a-f0-9]{64}", digest) or type(size) is not int or size <= 0:
            raise ValueError("Invalid attachment digest or byte size")
        if pdfs.setdefault(digest, size) != size:
            raise ValueError("One SHA-256 had two lengths")
        references[source] += 1
        if text_digest:
            if not re.fullmatch(r"[a-f0-9]{64}", text_digest):
                raise ValueError("Invalid searchable-text digest")
            text_sources.add(digest)
    for act, row in originals.items():
        per_act[act] = {}
        for doc in row["listed"]:
            if doc["status"] == "publisher_original_verified":
                count_doc(listing_run[act], doc["sha256"], doc["bytes"], doc.get("text_sha256"))
                per_act[act][doc["bitstream"]] = doc.get("publisher_md5")
    def match_listed(act, bitstream, checksum):
        if not bitstream or checksum.get("checkSumAlgorithm", "").lower() != "md5" or not checksum.get("value"):
            return
        for listed in originals.get(act, {}).get("listed", []):
            if listed["bitstream"] == bitstream and listed.get("publisher_md5") == checksum["value"].lower():
                per_act[act][bitstream] = listed["publisher_md5"]
                return
    if retained:
        key = str(retained["run_id"])
        if retained["inventory_sha256"] != sha or str(retained["source_run"]) not in sets:
            raise ValueError("Retained review does not bind the rendition source inventory/run")
        sets[key] = set()
        for finding in retained["items"]:
            if finding.get("error"):
                continue
            act = finding["item"]
            if (act not in inventory or finding["title_as_catalogued"] != inventory[act]["title"]
                    or finding["physical_pdf_page"] < 1 or not finding["independent_official_heading_page"]):
                raise ValueError("Retained review finding lacks its expected Act or source page")
            sets[key].add(act)
            count_doc(key, finding["observed_sha256"], finding["bytes"], finding["text_sha256"])
            match_listed(act, finding["bitstream"], finding["publisher_checksum"])
        inputs[key] = {"kind": "retained_rendition_review", "run_url": f"https://github.com/rajatyadav2505/NyayLean/actions/runs/{key}",
                       "reported_acts": len(retained["items"]), "acts_with_verified_pdf": len(sets[key])}
    for metadata, editions in alternates:
        key = str(metadata["run_id"])
        if metadata["inventory_sha256"] != sha or key in sets:
            raise ValueError("Official alternative edition inventory or run ID differs")
        requested = set(group_records(editions, "item"))
        if not requested <= ids or metadata["requested"] != len(requested):
            raise ValueError("Alternative edition ledger does not reconcile to its requested Acts")
        sets[key] = set()
        for doc in editions:
            if doc.get("method") == "unverified" and not doc.get("pdf_sha256"):
                continue
            act = doc["item"]
            pages = doc.get("pdf_pages")
            first, last = doc["act_page_range"]
            evidence = doc.get("page_evidence", [])
            if (doc["method"] != "official_alternative_edition" or doc["title"] != inventory[act]["title"]
                    or doc.get("dspace_original_verified") is not False
                    or type(pages) is not int or type(first) is not int or type(last) is not int
                    or not 1 <= first <= last <= pages or not evidence
                    or any(type(p.get("page")) is not int or not first <= p["page"] <= last
                           or p.get("printed_title") != doc["printed_title"]
                           or not all(p.get(k) for k in ("number", "date", "provision_markers", "method"))
                           for p in evidence)
                    or not doc.get("printed_title") or not doc.get("source_url", "").startswith("https://")
                    or str(doc["act_number"]) != inventory[act]["act_number"]
                    or str(doc["enactment_year"]) != inventory[act]["act_year"]
                    or doc["assent_date"] != inventory[act]["enactment_date_as_catalogued"]):
                raise ValueError("Alternative Act edition lacks source, heading, and exact enactment identity")
            sets[key].add(act)
            count_doc(key, doc["pdf_sha256"], doc["pdf_bytes"], doc.get("text_sha256"))
            # Alternate official editions add Act and PDF coverage only. They
            # have no inferred correspondence with current DSpace bitstreams.
        if (metadata["verified_acts"] != len(sets[key])
                or set(metadata["unresolved_items"]) != requested - sets[key]
                or metadata["distinct_verified_pdf_objects"] != len({d["pdf_sha256"] for d in editions if d.get("pdf_sha256")})):
            raise ValueError("Alternative edition verified and unresolved counts differ from its ledger")
        inputs[key] = {"kind": "official_alternative_edition", "run_url": f"https://github.com/rajatyadav2505/NyayLean/actions/runs/{key}",
                       "reported_acts": len({d["item"] for d in editions}), "acts_with_verified_pdf": len(sets[key]),
                       "editions_sha256": metadata["editions_sha256"]}
    unaudited = set()
    if audited_rows is not None:
        observed = {key: set() for key in sets if inputs[key]["kind"] == "official_renditions"}
        checked_items = {key: set() for key in observed}
        if set(audited_rows) != ids:
            raise ValueError("Rendition audit omitted source inventory items")
        for act, row in audited_rows.items():
            for run, outcome in row["runs"].items():
                if run not in observed:
                    continue
                checked_items[run].add(act)
                for doc in outcome["attachments"]:
                    observed[run].add(act)
                    count_doc(run, doc["sha256"], doc["bytes"], doc.get("text_sha256"))
                    match_listed(act, doc.get("bitstream"), doc.get("publisher_checksum", {}))
        for run, verified in observed.items():
            if verified != sets[run] & checked_items[run]:
                raise ValueError("Rendition audit and logged Act ID sets differ")
            unaudited.update(sets[run] - checked_items[run])
    overlaps = Counter()
    for act in ids:
        group = ",".join(key for key in inputs if act in sets[key])
        overlaps[group or "none"] += 1
    union = set().union(*sets.values())
    table = {}
    listing_counts = Counter()
    for act, row in inventory.items():
        source = originals.get(act)
        runs = ",".join(key for key in inputs if act in sets[key])
        if source is None or source.get("source_error"):
            table[act] = [act, row.get("title", ""), runs, "", "", "", "unknown", "unknown", listing_run.get(act, "")]
            listing_counts["unknown"] += 1
            continue
        docs = source["listed"]
        strict_count = sum(doc["status"] == "publisher_original_verified" for doc in docs)
        matched = len(per_act[act])
        if not docs:
            status = "empty_source_listing"
        elif matched == len(docs):
            status = "complete"
        else:
            status = ("partial" if matched else "none") if audited_rows is not None and act not in unaudited else "unknown"
        listing_counts[status] += 1
        strict = "true" if docs and strict_count == len(docs) else "false"
        table[act] = [act, row.get("title", ""), runs, len(docs), matched, strict_count, status, strict, listing_run[act]]
    coverage = {"inventory_acts": len(ids), "unique_acts_with_verified_pdf": len(union),
                "acts_without_a_verified_pdf_in_these_runs": len(ids - union), "exact_method_membership": dict(sorted(overlaps.items()))}
    coverage["current_listing_coverage"] = dict(sorted(listing_counts.items()))
    coverage["acts_with_all_publisher_originals"] = sum(fields[7] == "true" for fields in table.values())
    if audited_rows is not None and not unaudited:
        coverage.update(unique_pdf_hashes_across_runs=len(pdfs), unique_pdf_bytes_across_runs=sum(pdfs.values()),
                        unique_pdf_hashes_with_text=len(text_sources), verified_attachment_receipts_by_run=dict(references))
    elif audited_rows is not None:
        coverage.update(verified_acts_awaiting_rendition_byte_audit=len(unaudited),
                        audited_distinct_pdf_hashes=len(pdfs), audited_distinct_pdf_bytes=sum(pdfs.values()),
                        audited_verified_attachment_receipts_by_run=dict(references))
    else:
        coverage["document_hash_coverage"] = "Publisher-original SHA-256s are available. Combined rendition PDF hash totals await the source-archive audit."
    return {"schema_version": 1, "inventory_sha256": sha, "runs": inputs, "coverage": coverage,
            "listing_reference_run": pkey,
            "interpretation": "Act identity is the India Code inventory UUID. A complete listing requires every original bitstream in the reference run to have verified bytes or a source-identified rendition from the same bitstream and publisher MD5. The separate publisher-original count requires the original bytes themselves. Acquisition receipts do not establish legal effect."}, table


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--renditions", type=Path, nargs="+", required=True)
    p.add_argument("--originals", type=Path, required=True)
    p.add_argument("--original-manifest", type=Path, required=True)
    p.add_argument("--original-repairs", type=Path, help="validated optional transient listing-repair observation")
    p.add_argument("--retained-review", type=Path, help="offline recheck receipts from the retained government renditions")
    p.add_argument("--alternative-editions", nargs=2, action="append", type=Path, metavar=("COVERAGE", "EDITIONS"),
                   help="coverage.json and editions.jsonl for a verified alternative-edition run")
    p.add_argument("--rendition-ledger", type=Path)
    p.add_argument("--rendition-ledger-url", help="immutable public URL for the audited rendition ledger")
    p.add_argument("--inventory", type=Path, default=ROOT / "data/india_code/central_acts.jsonl")
    p.add_argument("--output", type=Path, default=ROOT / "data/act_texts/runs")
    a = p.parse_args()
    hashfile = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    inventory = group_records(read_lines(a.inventory), "id")
    pmanifest = json.loads(a.original_manifest.read_bytes())
    if hashfile(a.originals) != pmanifest["ledger_sha256"]:
        raise ValueError("Publisher ledger digest mismatch")
    manifests = [json.loads(path.read_bytes()) for path in a.renditions]
    alternates = []
    for info, editions in a.alternative_editions or []:
        metadata = json.loads(info.read_bytes())
        if metadata["editions_sha256"] != hashfile(editions):
            raise ValueError("Alternate edition ledger digest mismatch")
        alternates.append((metadata, read_lines(editions)))
    summary, table_rows = report(inventory, hashfile(a.inventory), manifests, group_records(read_lines(a.originals), "item"),
                              pmanifest, group_records(read_lines(a.rendition_ledger), "item") if a.rendition_ledger else None,
                              json.loads(a.original_repairs.read_bytes()) if a.original_repairs else None,
                              json.loads(a.retained_review.read_bytes()) if a.retained_review else None, alternates)
    if a.original_repairs:
        summary["original_repair_receipt_sha256"] = hashfile(a.original_repairs)
    if a.retained_review:
        summary["retained_review_receipt_sha256"] = hashfile(a.retained_review)
    if a.rendition_ledger:
        summary["audited_rendition_ledger_sha256"] = hashfile(a.rendition_ledger)
        if a.rendition_ledger_url:
            summary["audited_rendition_ledger_url"] = a.rendition_ledger_url
    a.output.mkdir(exist_ok=True, parents=True)
    table = a.output / "joined-acts.tsv"
    with table.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["india_code_item_id", "title", "verified_runs", "listed_attachments", "matched_listed_attachments",
                         "publisher_originals_verified", "listing_coverage", "all_publisher_originals_verified", "listing_reference_run"])
        writer.writerows(table_rows.values())
    summary["joined_acts_sha256"] = hashfile(table)
    (a.output / "joined-coverage.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
