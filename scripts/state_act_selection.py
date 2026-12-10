"""Reproduce the latest dated Act candidates in India Code's State/UT collections."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/india_code"
FROZEN = ROOT / "data/state_act_texts"
BATCH_SIZE = 30

# These words at the end of an instrument title identify explicit exceptions
# within a collection named Acts. A title ending in "... Ordinance Repeal Act"
# still qualifies. Unclassified titles require source review.
OTHER_INSTRUMENT = re.compile(
    r"\b(policy|ordinance|bill|rules|regulations|notification|order|scheme)\b"
    r"[\s.,()\-]*(?:\d{4})?[\s.,()\-]*$", re.IGNORECASE)


def jsonl(rows):
    return "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows).encode()


def read_rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def date_status(value, observed):
    if value is None or value == "":
        return "undated"
    try:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return "invalid_date"
        return "future_date" if date.fromisoformat(value) > observed else "eligible"
    except ValueError:
        return "invalid_date"


def explicit_title_type(title):
    if re.search(r"\bdraft (?:stage|translation|bill)\b", title, re.IGNORECASE):
        return "draft"
    match = OTHER_INSTRUMENT.search(title.strip())
    return match.group(1).lower() if match else None


def source_link(row):
    return {k: row[k] for k in ("id", "title", "url", "enactment_date_as_catalogued")}


def newest(rows):
    if not rows:
        return []
    value = max(r["enactment_date_as_catalogued"] for r in rows)
    return sorted((r for r in rows if r["enactment_date_as_catalogued"] == value), key=lambda r: r["id"])


def selection(source, jurisdiction=None):
    catalogue = json.loads((source / "coverage.json").read_bytes())
    observed = date.fromisoformat(catalogue["reviewed_on"])
    acts = source / "state_acts.jsonl"
    digest = hashlib.sha256(acts.read_bytes()).hexdigest()
    if digest != catalogue["capture"]["state_ut_sha256"]:
        raise ValueError("State/UT inventory SHA-256 differs from the capture receipt")
    scopes = {r["title"]: r for r in read_rows(source / "collections.jsonl") if r["title"].casefold() != "central"}
    rows = read_rows(acts)
    counts = Counter(r["jurisdiction"] for r in rows)
    if (len(scopes) != catalogue["state_ut_act_collections"]
            or len(rows) != catalogue["state_ut_act_records"] or len({r["id"] for r in rows}) != len(rows)
            or counts != Counter({name: scope["reported_records"] for name, scope in scopes.items()})):
        raise ValueError("State/UT collection membership does not reconcile with source counts")
    names = sorted(scopes)
    if jurisdiction:
        match = [n for n in names if n.casefold() == jurisdiction.strip().casefold()]
        if not match:
            raise ValueError("Choose an exact State/UT collection name from: " + ", ".join(names))
        names = match
    selected, jurisdictions = [], []
    for name in names:
        members = [row for row in rows if row["jurisdiction"] == name]
        statuses = Counter()
        eligible, exclusions = [], []
        for row in members:
            status = date_status(row["enactment_date_as_catalogued"], observed)
            statuses[status] += 1
            if status == "eligible":
                eligible.append(row)
            else:
                exclusions.append({**source_link(row), "reason": status})
        raw = newest(eligible)
        candidates = [row for row in eligible if not explicit_title_type(row["title"])]
        latest = newest(candidates)
        chosen = sorted(members, key=lambda r: r["id"]) if jurisdiction else latest
        selected.extend(chosen)
        scope = {
            "jurisdiction": name, "collection_url": scopes[name]["url"], "collection_records": len(members),
            "dated_on_or_before_observation": len(eligible),
            "undated": statuses["undated"], "invalid_date": statuses["invalid_date"],
            "future_date": statuses["future_date"], "date_exclusions": exclusions,
            "latest_date_in_collection": raw[0]["enactment_date_as_catalogued"] if raw else None,
            "latest_collection_items": [
                {**source_link(r), "explicit_other_type": explicit_title_type(r["title"])} for r in raw],
            "latest_candidate_date": latest[0]["enactment_date_as_catalogued"] if latest else None,
            "latest_candidate_ids": [r["id"] for r in latest],
            "selected_for_download": len(chosen),
        }
        if not latest:
            scope["reason"] = ("empty collection" if not members else
                               "no eligible enactment date" if not eligible else
                               "all dated titles explicitly identify a different instrument or a draft")
        jurisdictions.append(scope)
    content = jsonl(selected)
    report = {
        "source": catalogue["source"], "observation_date": str(observed),
        "capture": catalogue["capture"]["coverage_url"], "inventory_sha256": digest, "inventory_records": len(rows),
        "mode": "complete_one_collection" if jurisdiction else "latest_dated_act_candidates",
        "selected_records": len(selected), "selection_sha256": hashlib.sha256(content).hexdigest(),
        "jurisdictions": jurisdictions,
        "interpretation": [
            "Rank uses the portal's enactment-date field observed on the capture date. Dates may refer to an extension or another event. Gazette dates, territorial applicability and later amendments require verification.",
            "Latest mode retains all ties at the greatest eligible date after omitting titles explicitly labelled as a draft, policy, ordinance, bill, rules, regulations, notification, order or scheme. The raw collection winners are listed alongside the candidates.",
            "A jurisdiction collection can include an Act made by Parliament, an amendment, or an instrument extending a law to that territory. Full-collection mode retrieves every inventory member including undated and explicitly different instrument types.",
            "An item, an attached PDF and a verified current consolidation are distinct levels of coverage. Acquisition receipts identify the documents and record missing or unverified sources.",
        ],
    }
    return {"selection.jsonl": content, "coverage.json": (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()}



def audit_capture(directory, inventory, part):
    """Account for each requested item and verify attached PDF and text objects."""
    if __package__:
        from .act_texts import file_hash, key_for, parse_part, valid_copy
    else:
        from act_texts import file_hash, key_for, parse_part, valid_copy
    index, total = parse_part(part)
    requested = {r["id"]: r for r in read_rows(inventory)[index - 1::total]}
    summary = json.loads((directory / "summary.json").read_bytes())
    if (summary["part"] != part or summary["attempted_records"] != len(requested)
            or summary["inventory_sha256"] != file_hash(inventory)):
        raise ValueError("acquisition summary differs from requested inventory and shard")
    results, files, derived = [], set(), set()
    records = {p.stem: json.loads(p.read_bytes()) for p in (directory / "records").glob("*.json")}
    failures = {p.stem: json.loads(p.read_bytes()) for p in (directory / "failures").glob("*.json")}
    if set(records) | set(failures) != {key_for(i) for i in requested}:
        raise ValueError("missing or unexpected item receipts")
    for identifier, row in requested.items():
        address = key_for(identifier)
        record, failure = records.get(address), failures.get(address)
        for entry in (record, failure):
            if entry and entry["source"] != row:
                raise ValueError(f"{identifier}: mismatched source row")
        if failure and (failure.get("stage") not in {"pdf", "text"} or not failure.get("error")):
            raise ValueError(f"{identifier}: missing failure evidence")
        if (record is None) != (failure is not None and failure["stage"] == "pdf"):
            raise ValueError(f"{identifier}: inconsistent item outcome")
        pdfs = []
        if record:
            if record.get("status") not in {"downloaded", "partial"} or not record.get("attachments"):
                raise ValueError(f"{identifier}: incomplete acquisition receipt")
            for item in record["attachments"]:
                sha = item["sha256"]
                if not valid_copy(directory, item):
                    raise ValueError(f"{identifier}: incorrect PDF size or hash")
                edition = directory / "editions" / key_for(item["url"]) / (sha + ".json")
                receipt = json.loads(edition.read_bytes())
                if any(receipt[k] != item[k] for k in ("url", "sha256", "bytes", "verification")):
                    raise ValueError(f"{identifier}: original edition receipt differs")
                files.add(sha)
                text = directory / "text" / (sha + ".txt")
                if text.is_file():
                    info = json.loads(text.with_suffix(".json").read_bytes())
                    if info["pdf_sha256"] != sha or info["text_sha256"] != file_hash(text):
                        raise ValueError(f"{identifier}: text receipt differs from captured bytes")
                    derived.add(sha)
                elif not failure or failure["stage"] != "text":
                    raise ValueError(f"{identifier}: unaccounted missing extraction")
                pdfs.append({"sha256": sha, "verification": item["verification"], "retrieved_url": item["url"],
                             "original_url": item.get("original_url", item["url"]),
                             "text_available": text.is_file()})
        results.append({**source_link(row), "jurisdiction": row["jurisdiction"],
                        "pdf_status": record["status"] if record else failure["category"], "pdfs": pdfs,
                        **({"failure": failure["error"]} if failure else {})})
    if (len(files) != summary["unique_pdfs_in_cache"] or len(derived) != summary["texts_in_cache"]
            or sum(f["stage"] == "pdf" for f in failures.values()) != summary["pdf_failures"]
            or sum(f["stage"] == "text" for f in failures.values()) != summary["text_failures"]
            or sum(r["status"] == "partial" for r in records.values()) != summary["partially_downloaded_records"]
            or sum(f.get("category") == "empty_source_listing" for f in failures.values()) != summary["records_with_empty_source_listing"]):
        raise ValueError("published item, PDF, text or failure counts differ from observed receipts")
    (directory / "outcomes.jsonl").write_bytes(jsonl(results))
    print(f"{part}: {len(results)} items reconciled, {len(files)} verified PDF objects, {len(derived)} text objects")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jurisdiction", help="select every item in one named source collection, including undated records")
    parser.add_argument("--check", action="store_true", help="verify both frozen latest-selection files")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--matrix", action="store_true", help="emit deterministic shard numbers for the collector")
    parser.add_argument("--audit", type=Path, help="verify a collector output directory and write per-item outcomes")
    parser.add_argument("--inventory", type=Path, help="exact selected inventory passed to the collector")
    parser.add_argument("--part", help="index/total of this batch")
    args = parser.parse_args()
    if args.audit:
        if not args.inventory or not args.part:
            parser.error("--audit needs --inventory and --part")
        audit_capture(args.audit, args.inventory, args.part)
        return
    if args.jurisdiction is not None and not args.jurisdiction.strip():
        parser.error("provide a jurisdiction name or omit --jurisdiction for latest only")
    if args.jurisdiction and not args.matrix and (not args.output or args.output.resolve() == FROZEN.resolve()):
        parser.error("use a separate --output directory for a complete jurisdiction")
    try:
        files = selection(SOURCE, args.jurisdiction)
    except ValueError as exc:
        parser.error(str(exc))
    destination = args.output or FROZEN
    if args.matrix:
        count = len(files["selection.jsonl"].splitlines())
        print(json.dumps(list(range(1, max(1, (count + BATCH_SIZE - 1) // BATCH_SIZE) + 1))))
        return
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = destination / name
        if args.check:
            if not path.is_file() or path.read_bytes() != content:
                parser.error(f"stale or missing frozen selection: {path}")
        else:
            path.write_bytes(content)
    report = json.loads(files["coverage.json"])
    print(f"{report['selected_records']} records from {len(report['jurisdictions'])} State/UT collections; "
          f"selection SHA-256 {report['selection_sha256']}")


if __name__ == "__main__":
    main()
