"""Join dated legal findings, adjudicated conflicts and source-register discrepancies."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from legal_conflicts import conflict_entries
from legal_status import outdated_entries, source
from issues import enrich


ROOT = Path(__file__).resolve().parents[1]
REVIEWED_ON = "2026-12-10"
SCHEDULE = "https://www.indiacode.nic.in/bitstream/123456789/19719/1/A202337.pdf#page=3"
DIRECTORY = "https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf"


def state_citation_conflicts():
    reviews = json.loads((ROOT / "data/status/state_citation_conflicts.json").read_text(encoding="utf-8"))
    keys = {(review["jurisdiction"], review["item_id"]) for review in reviews}
    with (ROOT / "data/india_code/state_acts.jsonl").open(encoding="utf-8") as stream:
        catalogue = {(row["jurisdiction"], row["id"]): row for row in map(json.loads, stream)
                     if (row["jurisdiction"], row["id"]) in keys}
    entries = []
    for review in reviews:
        state = review["jurisdiction"]
        item = catalogue.get((state, review["item_id"]))
        if (not item or item["act_year"] != review["catalogue_year"] or item["act_number"] != review["catalogue_number"]
                or (int(item["act_number"]), item["act_year"]) == (int(review["gazette_number"]), review["gazette_year"])):
            raise ValueError(f"Review the changed {state} Act citation for {review['item_id']}")
        page = review["gazette_page"]
        summary = (f"The India Code Act Number and Act Year fields identify Act {item['act_number']} of "
                   f"{item['act_year']}. The English Gazette heading identifies {state} Act "
                   f"{review['gazette_number']} of {review['gazette_year']}.")
        if review.get("context"):
            summary += " " + review["context"]
        sources = [source(f"India Code, {state} record, Act Number and Act Year fields", item["url"]),
                   source(f"{review['gazette_citation']}, English heading, PDF page {page}",
                          f"{review['gazette_url']}#page={page}")]
        if review.get("official_text_url"):
            sources.append(source("India Code, English Act, heading and section 1(2), PDF page 1", review["official_text_url"]))
        entries.append({
            "id": review["id"], "category": "conflict", "kind": "Conflicting source citations",
            "title": review["title"], "jurisdiction": item["jurisdiction"], "sourceRecordId": item["id"],
            "provision": f"{state} · Citation in the India Code record and the enacted Gazette heading",
            "summary": summary,
            "limits": "This finding compares Act identifiers. Validity, commencement and subsequent amendments require separate legal evidence.",
            "sources": sources,
        })
    return entries


def status_register(findings, observations=None):
    historical = outdated_entries()
    by_id = {entry["id"]: entry for entry in historical}
    grey = json.loads((ROOT / "data/status/grey_areas.json").read_text(encoding="utf-8"))
    by_grey_id = {entry["id"]: entry for entry in grey}
    privilege = by_grey_id["assembly-privilege-press-freedom"]
    conflicts = conflict_entries(findings)
    conflicts.append({
        "id": "assembly-privilege-reference", "category": "conflict",
        "kind": "Apparent tension identified by referring bench",
        "title": "Legislative privilege and fundamental rights in reports of Assembly proceedings",
        "provision": privilege["provision"],
        "summary": "The 2004 referring bench identified an apparent tension between observations in M.S.M. Sharma and Special Reference No. 1 of 1964. It sought a larger bench’s answer on the interaction of legislative privilege and fundamental rights.",
        "limits": privilege["limits"], "sources": privilege["sources"],
        "related": "./status.html#entry/" + privilege["id"],
    })
    for serial in ("672", "733", "834"):
        prior = by_id["repeal-" + serial]
        conflicts.append({
            "id": "citation-" + serial, "category": "conflict",
            "kind": "Conflicting source citations", "title": prior["title"],
            "provision": "Repealing and Amending Act, 2023, section 2 and First Schedule",
            "summary": f"Directory row {serial} names Act 23 of 2023 as the repealer. The enacted First Schedule to Act 37 of 2023 lists this enactment.",
            "limits": "The discrepancy concerns the identity of the repealing instrument. The enacted Schedule supplies the legal reference.",
            "sources": [{"title": "Enacted First Schedule", "url": SCHEDULE},
                        {"title": "Legislative Department repeal directory", "url": DIRECTORY}],
            "related": "./status.html#entry/" + prior["id"],
        })
    entries = enrich(historical + grey + conflicts + state_citation_conflicts())
    ids = set()
    for row in entries:
        if not all(isinstance(row.get(key), str) and row[key].strip()
                   for key in ("id", "title", "kind", "provision", "summary", "limits")):
            raise ValueError(f"Incomplete status finding: {row.get('id')}")
        if row["id"] in ids or row["category"] not in {"outdated", "grey", "conflict", "review"}:
            raise ValueError(f"Invalid status identity or category: {row['id']}")
        ids.add(row["id"])
        if not row.get("sources") or any(not s.get("title") or urlsplit(s["url"]).scheme != "https"
                                         or not urlsplit(s["url"]).hostname for s in row["sources"]):
            raise ValueError(f"Missing authority in {row['id']}")
    if observations is not None:
        if not isinstance(observations, list) or not observations:
            raise ValueError("Lean returned no issue observations")
        lookup = {row["id"]: row for row in entries}
        points = set()
        for observation in observations:
            key = observation["entryId"], observation["point"]
            if key[0] not in lookup or key in points or not observation["result"]:
                raise ValueError(f"Invalid Lean issue observation: {key}")
            points.add(key)
            lookup[key[0]].setdefault("evidenceChecks", []).append(observation)
    return {"coverage": {"asOf": REVIEWED_ON, "repealDirectoryRows": 1724,
                         "spentDirectoryRows": 14}, "entries": entries}
