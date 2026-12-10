"""Recheck two known Central Act renditions using only a previous GitHub archive."""
import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from act_identity import PRINTED_HEADINGS, title_words
from act_texts import ROOT, check_title_page, extract_pdf_text, file_hash, key_for, save_json, timestamp
from state_act_receipts import api, materialize

REPO = "rajatyadav2505/NyayLean"
SOURCE_RUN = 48509563181
TARGETS = {
    "3f827aa5-f5e5-40da-9771-3e9d8067e422": "5b02f3b8-eb02-4156-80e2-0d11d8cb7ee3",
    "959aa480-f7b1-4335-91b1-37d81993adb1": "cbcc0aa9-14af-4c37-b650-8fc33b33aee4",
}


def verify(row, stream, root, dest):
    canonical = f"https://indiacode.gov.in/server/api/core/bitstreams/{stream}/content"
    fail = json.loads((root / "failures" / (key_for(row["id"]) + ".json")).read_bytes())
    candidates = list((root / "review" / "receipts" / key_for(canonical)).glob("*.json"))
    if len(candidates) != 1 or fail["source"]["id"] != row["id"] or canonical not in fail["error"]:
        raise ValueError("The source failure does not bind exactly one retained rendition")
    prior = json.loads(candidates[0].read_bytes())
    sha = prior["sha256"]
    if not re.fullmatch("[a-f0-9]{64}", sha):
        raise ValueError("Invalid retained document SHA-256")
    original = root / "review" / "pdf" / (sha + ".pdf")
    if (prior["verification"] != "identity_unverified" or sha != candidates[0].stem or prior["url"] != canonical
            or prior["final_url"] != canonical or prior["bytes"] != original.stat().st_size or file_hash(original) != sha):
        raise ValueError("Retained canonical URL, byte length, SHA-256 or earlier classification differs")
    identity = {"title": row["title"], "act_number": row["act_number"], "year": row["act_year"],
                "jurisdiction": "central", "enactment_date": row["enactment_date_as_catalogued"], "language": "en"}
    for key in ("title", "act_number", "year"):
        if str(prior["expected_identity"][key]) != str(identity[key]):
            raise ValueError("The earlier expected identity belongs to a different Act")
    evidence = check_title_page(original, identity)
    page = evidence["matched_page"]
    printed = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), str(original), "-"],
                             check=True, capture_output=True, timeout=45).stdout.decode("utf-8", errors="replace")
    day = date.fromisoformat(identity["enactment_date"])
    date_pattern = rf"\b0?{day.day}(?:st|nd|rd|th)? (?:of )?{day.strftime('%B').lower()} {day.year}\b"
    if not re.search(date_pattern, title_words(printed)):
        raise ValueError("Full enactment date is absent from the matched physical page")
    key = re.sub(r" [0-9]{4}$", "", title_words(row["title"]).removeprefix("the "))
    variant, variant_year, cited = PRINTED_HEADINGS[key, row["act_number"], row["act_year"]]
    heading = evidence["evidence"]["printed_heading"]
    if heading.removeprefix("the ") not in (variant, f"{variant} {variant_year}"):
        raise ValueError("The retained PDF heading differs from the individually reviewed variant")
    with original.open("rb") as handle:
        delivered_md5 = hashlib.file_digest(handle, "md5").hexdigest()
    if prior.get("observed_source_checksum") != delivered_md5:
        raise ValueError("Recorded served MD5 differs from the retained bytes")
    target = dest / "pdf" / original.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(original, target)
    extract_pdf_text(dest, sha, "pdftotext")
    native = json.loads((dest / "text" / (sha + ".json")).read_bytes())
    return {"item": row["id"], "title_as_catalogued": row["title"], "bitstream": stream, "original_url": canonical,
            "verified_page_url": canonical + f"#page={page}", "physical_pdf_page": page,
            "printed_heading": heading, "printed_identifier": evidence["evidence"]["printed_identifier"],
            "enactment_date": day.isoformat(), "independent_official_heading_page": cited,
            "observed_sha256": sha, "bytes": prior["bytes"], "observed_md5": delivered_md5,
            "publisher_checksum": prior["source_metadata"]["checksum"], "publisher_bytes": prior["source_metadata"]["bytes"],
            "text_sha256": native["text_sha256"], "text_bytes": (dest / "text" / (sha + ".txt")).stat().st_size,
            "original_retrieved_at": prior["retrieved_at"], "verified_at": timestamp(),
            "verification": "offline_official_rendition_heading_identifier_enactment_date"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    actions = f"repos/{REPO}/actions"
    run = api(f"{actions}/runs/{SOURCE_RUN}")
    if (run["head_repository"]["full_name"] != REPO or run["head_branch"] != "main"
            or run["path"] != ".github/workflows/source-documents.yml"):
        raise ValueError("Unexpected source run identity")
    artifacts = api(f"{actions}/runs/{SOURCE_RUN}/artifacts?per_page=100")["artifacts"]
    inv = ROOT / "data/india_code/central_acts.jsonl"
    current = [json.loads(line) for line in inv.read_bytes().splitlines()]
    report = {"run_id": int(os.environ["GITHUB_RUN_ID"]), "source_run": SOURCE_RUN, "source_commit": run["head_sha"],
              "inventory_sha256": file_hash(inv), "items": []}
    for index, row in enumerate(current):
        if row["id"] not in TARGETS:
            continue
        shard = index % 12 + 1
        matched = [a for a in artifacts if a["name"] == f"official-central-acts-{shard}-of-12"
                   and a["workflow_run"]["id"] == SOURCE_RUN]
        if len(matched) != 1:
            raise ValueError("Missing unique recovered shard")
        artifact = matched[0]
        record = {"item": row["id"], "artifact_id": artifact["id"], "source_archive_sha256": artifact["digest"].split(":")[1]}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                materialize(REPO, artifact, root)
                summary = json.loads((root / "summary.json").read_bytes())
                if summary["part"] != f"{shard}/12" or summary["inventory_sha256"] != report["inventory_sha256"]:
                    raise ValueError("Inventory changed since acquisition")
                record.update(verify(row, TARGETS[row["id"]], root, args.output))
        except (KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
            record["error"] = str(error)
        report["items"].append(record)
    if {r["item"] for r in report["items"]} != set(TARGETS):
        raise ValueError("An expected Act is absent from the inventory")
    save_json(args.output / "findings.json", report)
    print("NYAYLEAN_RETAINED_REVIEW " + json.dumps(report, ensure_ascii=False))
    print("NYAYLEAN_RETAINED_REVIEW_SHA256 " + file_hash(args.output / "findings.json"))
    return int(any(row.get("error") for row in report["items"]))


if __name__ == "__main__":
    raise SystemExit(main())
