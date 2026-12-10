#!/usr/bin/env python3
"""Build the complete static public explorer from versioned, offline source registers."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path
from agent_topics import write_topics
from constitution import build as build_constitution

ROOT = Path(__file__).resolve().parents[1]
COI = json.loads((ROOT / "data/constitution/edition.json").read_text())
SCI = "https://api.sci.gov.in/supremecourt/"
INDIA = "https://www.indiacode.nic.in/bitstream/123456789/"


def read_jsonl(path):
    with (ROOT / path).open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def read_table(path, delimiter=","):
    with (ROOT / path).open(newline="") as table:
        yield from csv.DictReader(table, delimiter=delimiter)


def model(path, marker):
    for n, line in enumerate((ROOT / path).read_text().splitlines(), 1):
        if line.startswith(marker):
            return f"../{path}#L{n}"
    raise ValueError(f"Missing model declaration: {marker}")


def initial_records():
    rows = [
        ("Judgment","Rajnesh v Neha","4 November 2020 · successive maintenance proceedings",SCI+"2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf#page=55","Each earlier proceeding is disclosable. An earlier award raises a separate question of adjustment. Part B VI(a).","NyayLean/Judgments.lean","theorem each_prior_proceeding"),
        ("Act","Bharatiya Nagarik Suraksha Sanhita, 2023","Section 531 · repeal and savings",INDIA+"20099/1/eng.pdf","A qualifying proceeding pending immediately before commencement continues under the predecessor procedure. Check identity, kind and pendency.","NyayLean/Statutes.lean","def crpcSaving"),
        ("Judgment","Association for Democratic Reforms v Union of India","2024 INSC 113 · electoral bonds","https://webapi.sci.gov.in/supremecourt/2017/27935/27935_2017_1_1501_50573_Judgement_15-Feb-2024.pdf","The majority assigned distinct constitutional grounds to the specified measures in paragraph 216. The model also distinguishes purchase from encashment.","NyayLean/Judgments.lean","def groundInMajorityConclusion"),
        ("Judgment","Bilkis Yakub Rasool v Union of India","2024 INSC 24 · remission",SCI+"2022/38741/38741_2022_12_1501_49383_Judgement_08-Jan-2024.pdf","Under the State limb of CrPC section 432(7), transferring a prisoner does not by itself change the appropriate government.","NyayLean/Judgments.lean","def appropriateGovernment"),
        ("Act","Right to Information Act, 2005","Section 6(3) · transfer of requests",INDIA+"2065/5/a2005-22.pdf#page=7","Five days is the outer limit. Transfer as soon as practicable and immediate notice to the applicant are separate duties.","NyayLean/Statutes.lean","def transferDutiesSatisfied"),
        ("Order","State Bank of India v Association for Democratic Reforms","11 March 2024 · follow-on directions",SCI+"2024/10865/10865_2024_1_302_51365_Judgement_11-Mar-2024.pdf","The March decision changed the deadlines for SBI and ECI. The model covers the stated decisions and leaves later directions open.","NyayLean/Judgments.lean","def cutoffs"),
        ("Judgment","Sanofi India Ltd v Central Bureau of Investigation","2026 INSC 957 · corporate attribution","https://www.sci.gov.in/view-pdf/?diary_no=133492019&from=latest_judgements_order&order_date=2026-09-07&type=j","The modeled screening question distinguishes plausible allegations of act and mental state from naming or arraigning an individual.","NyayLean/Judgments.lean","def meetsParagraph196"),
        ("Act","Constitution of India","Article 20(1) · conviction and penalty",COI["url"],"The law at the date of the conduct supplies the comparator. The model separates the existence of an offence from an increase in comparable penalty.","NyayLean/Constitution.lean","def passesArticle20_1"),
        ("Act","Bharatiya Sakshya Adhiniyam, 2023","Section 170 · evidence",INDIA+"20063/1/aa202347.pdf#page=51","Tests the pending-proceeding saving separately from the procedural transition in BNSS section 531.","NyayLean/Statutes.lean","def evidenceActSaving"),
        ("Act","Income-tax Act, 2025","Section 536(2)(h) · Finance Act 2026 amendment","https://egazette.gov.in/WriteReadData/2026/271439.pdf#page=65","Models the limited transition for subsequent inclusion of a prior benefit under the former head of income.","NyayLean/Statutes.lean","def postTransitionIncome")]
    return [[*r[:5],model(r[5],r[6])] for r in rows]


def register(preview=False, status_entries=()):
    flags, state_status = {}, {}
    for entry in status_entries:
        flags[entry["id"]] = [entry["kind"], entry["provision"]]
        if entry.get("sourceRecordId"):
            state_status.setdefault((entry["jurisdiction"], entry["sourceRecordId"]), []).append(entry["id"])
    # These identities are Central Act year and number. State Act numbers are
    # issued independently and must never inherit a Central Act finding.
    central_status = {
        ("1860", "45"): "repeal-13", ("1872", "1"): "repeal-22",
        ("1891", "18"): "bankers-books-evidence-1891", ("1898", "6"): "repeal-57",
        ("1944", "1"): "repeal-119", ("1961", "43"): "repeal-398",
        ("1974", "2"): "repeal-659", ("1985", "61"): "directory-519",
    }
    def mark(row, *identifiers):
        matches = [[key, *flags[key]] for key in dict.fromkeys(identifiers) if key in flags]
        if matches:
            row.append(matches)
        return row

    rows = initial_records()
    for row in rows:
        if row[1] == "Association for Democratic Reforms v Union of India":
            mark(row, "adr-information", "adr-equality")
    for r in read_table("data/statute_examples_repeals.tsv","\t"):
        detail = f"Directory no. {r['serial']} · {r['year']} {r['act_number']}"
        reason = "Directory identifies the repealing instrument as " + r["repealed_by"] + ". Consult commencement and savings."
        if r["serial"] in ("672","733","834"):
            reason += " The enacted First Schedule identifies Act 37 of 2023; the directory's citation disagrees."
        row = ["Repeal", r["act_title"], detail, "https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf", reason, ""]
        rows.append(mark(row, "repeal-" + r["serial"], "citation-" + r["serial"]))
    if not preview:
        from catalogue import INVENTORIES, normalize
        receipt_path = "data/sci/receipts/documents.jsonl"
        coverage = json.loads((ROOT / "data/sci/receipts/coverage.json").read_text())
        if hashlib.sha256((ROOT / receipt_path).read_bytes()).hexdigest() != coverage["public_manifest_sha256"]:
            raise ValueError("Supreme Court document receipts disagree with their published checksum")
        receipt_rows = list(read_jsonl(receipt_path))
        receipts = {row["id"]: row for row in receipt_rows}
        if len(receipts) != len(receipt_rows) or len(receipts) != coverage["verified_records"]:
            raise ValueError("Supreme Court document receipts have duplicate IDs or incorrect coverage")
        types = {
            "centralAct": "Act", "stateOrUTAct": "Act", "centralAssent": "Act",
            "centralDirectoryEntry": "Act",
            "recentOrderListing": "Order", "recentJudgmentListing": "Judgment",
            "landmarkListing": "Judgment",
        }
        for inventory in INVENTORIES:
            if inventory.kind not in types:
                continue
            for rec in normalize(inventory):
                meta = rec["metadata"]
                date = (meta.get("date") or meta.get("enactment_date_as_catalogued") or
                        meta.get("enactment_date") or meta.get("assent_date") or meta.get("act_year") or meta.get("year"))
                details = [inventory.name.replace("-", " "), meta.get("jurisdiction"), date, meta.get("case_number")]
                annotation = meta.get("directory_annotation", "unassessed")
                if annotation != "unassessed":
                    details.append(annotation.replace("_", " "))
                detail = " · ".join(str(value) for value in details if value)
                scope = inventory.scope + " This entry supplies a source locator. Its holdings or provisions require separate formalization."
                url = meta.get("direct_pdf_url") or rec["url"]
                if inventory.kind in ("landmarkListing", "recentJudgmentListing", "recentOrderListing"):
                    receipt = receipts.pop(rec["id"], None)
                    if receipt is None or receipt["kind"] != meta["kind"]:
                        raise ValueError(f"Missing or mismatched Supreme Court receipt for {rec['id']}")
                    url = receipt["url"]
                row = [types[inventory.kind], rec["title"], detail, url, scope, ""]
                if inventory.kind in ("centralDirectoryEntry", "centralAct"):
                    key = str(meta.get("act_year") or meta.get("year")), str(meta.get("act_number"))
                    directory_id = "directory-" + rec["id"] if inventory.kind == "centralDirectoryEntry" else None
                    mark(row, directory_id, central_status.get(key))
                elif inventory.kind == "stateOrUTAct":
                    mark(row, *state_status.get((meta["jurisdiction"], meta["id"]), []))
                rows.append(row)
        if receipts:
            raise ValueError("Supreme Court document receipts contain uncatalogued records")
    partitions = {r["year"]: r["english_index_url"] for r in read_table("data/vanga/years.csv")}
    groups = {}
    for record in read_table("data/vanga/english_members.csv"):
        key = (record["year"], record["archive"])
        groups.setdefault(key, []).append(record["filename"])
    archives = [[year, name, partitions[year], members] for (year, name), members in groups.items()]
    return {"records": rows, "archives": archives}


def build(dest,preview=False,references=None):
    from status_register import status_register
    from judgment_audit import build as build_judgment_audit, lean_result
    dest.mkdir(parents=True,exist_ok=True)
    for name in ("web","NyayLean","data/arguments","data/constitution","data/maxims","data/india_code","data/prior_use","data/interpretation"):
        if (ROOT/name).exists():
            shutil.copytree(ROOT/name,dest/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns("records.json"))
    sci_dir = Path("data/sci")
    (dest / sci_dir / "receipts").mkdir(parents=True, exist_ok=True)
    for name in ("landmarks.jsonl", "latest_judgments.jsonl", "latest_orders.jsonl",
                 "receipts/coverage.json", "receipts/documents.jsonl"):
        shutil.copyfile(ROOT / sci_dir / name, dest / sci_dir / name)
    joined_dir = Path("data/act_texts/runs")
    joined_files = (joined_dir / "joined-coverage.json", joined_dir / "joined-acts.tsv")
    if all((ROOT / path).is_file() for path in joined_files):
        (dest / joined_dir).mkdir(parents=True, exist_ok=True)
        for path in joined_files:
            shutil.copyfile(ROOT / path, dest / path)
    write_topics(dest / "web" / "agent-topics")
    findings = []
    observations = None
    if not preview:
        for script, output in (("export_conflicts.lean","conflicts.json"), ("export_pairs.lean","conflict-pairs.json"), ("export_reasoning.lean","reasoning.json"), ("export_interpretation.lean","reviews.json")):
            data = lean_result(script)
            (dest/"web"/output).write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")))
            if output == "conflicts.json":
                findings = data
        observations = lean_result("export_issues.lean")
    constitution = build_constitution()
    if references:
        extracted = json.loads(references.read_text())
        if extracted["edition"]["sha256"] != COI["sha256"]:
            raise ValueError("Cross-references belong to a different constitutional edition")
        constitution["edges"].extend(extracted["edges"])
        constitution["extraction"] = extracted["coverage"]
        for row in constitution["articles"]:
            row["text_page"] = extracted["coverage"]["matched_articles"].get(row["article"])
    (dest/"web/constitution.json").write_text(json.dumps(constitution, ensure_ascii=False, separators=(",",":")))
    status = status_register(findings, observations)
    (dest/"web/status.json").write_text(json.dumps(status, ensure_ascii=False, separators=(",",":")))
    (dest/"web/judgment-reviews.json").write_text(json.dumps(build_judgment_audit(preview), ensure_ascii=False, separators=(",",":")))
    (dest/"web/records.json").write_text(json.dumps(register(preview, status["entries"]),ensure_ascii=False,separators=(",",":")))
    (dest/"index.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=web/"><title>NyayLean</title><a href="web/">Open NyayLean</a></html>\n')
    (dest/".nojekyll").touch()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path,default=ROOT/"dist")
    parser.add_argument("--preview",action="store_true",help="preview during acquisition; skips SCI and India Code discovery rows")
    parser.add_argument("--references", type=Path, help="Literal references extracted from the pinned Constitution edition")
    args=parser.parse_args()
    build(args.dest,args.preview,args.references)
