"""Add per-source legal histories and distinguish interpretive questions from evidence gaps."""
import csv
import json
from pathlib import Path

from legal_status import enacted_schedules, lean_rows, source

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TELECOM = "https://www.indiacode.nic.in/bitstream/123456789/20101/1/a2023-44.pdf#page=24"
RAJYA_SABHA = "https://sansad.in/getFile/annex/271/AU2090_GeW0T8.pdf?source=pqars"
EXCISE = "https://www.indiacode.nic.in/bitstream/123456789/15689/5/A2017-12.pdf#page=114"
CGST = "https://www.indiacode.nic.in/indiacode/handle/123456789/15689?view_type=browse"
SCHEDULE_DATES = {"2023": "17 Dec 2023", "2025": "20 Dec 2025"}


def read_table(name):
    with (DATA / name).open(encoding="utf-8", newline="") as input_file:
        return list(csv.DictReader(input_file, delimiter="\t"))


def add_histories(entries):
    directory = {r["serial"]: r for r in read_table("statute_examples_repeals.tsv")}
    chronological = {r["serial"]: r for r in read_table("legislative_directory/chronological.tsv")}
    dated = {(str(y), str(n)): day for _, y, n, _, _, day in lean_rows("NyayLean/Statutes.lean", "replacements")}
    schedules = enacted_schedules()
    for item in entries:
        prefix, _, serial = item["id"].partition("-")
        if prefix == "directory":
            r = chronological[serial]
            item["timeline"] = [[r["year"], f"Enactment identified as Act {r['act_number']}."],
                                ["Directory annotation", item["summary"]]]
        elif prefix == "repeal":
            r = directory[serial]
            key = r["year"], r["act_number"]
            times = [[r["year"] or "Regnal citation", "Former instrument identified as " + r["act_number"] + "."],
                     ["Directory entry " + serial, r["repealed_by"]]]
            if key in schedules:
                schedule = schedules[key]
                times.append([SCHEDULE_DATES[schedule[2]], f"The enacted {schedule[1]} lists this Act. Section 2 gives effect to repeal and section 4 sets out savings."])
            elif key in dated:
                times.append([dated[key], item["summary"]])
            else:
                times.append(["Commencement", "This directory row supplies the repealing instrument. Its effective date requires independent verification."])
            item["timeline"] = times
        elif item["id"] == "bankers-books-evidence-1891":
            item["timeline"] = [["1891", "Act 18 established the former regime."],
                                [dated["1891", "18"], "The successor Act commenced with the savings in section 16."]]


def enrich(entries):
    """Use the existing directory entries and their stable Explorer IDs."""
    add_histories(entries)
    by_id = {item["id"]: item for item in entries}
    for serial in ("37", "92"):
        row = by_id["repeal-" + serial]
        row.update(kind="Repeal listed · commencement unverified", limits=(
            "Section 60 of the Telecommunications Act contains the repeal and savings. Four verified Gazette notices commence other provisions. The review through 10 December 2026 found no official notice appointing a date for section 60. A date for this repeal remains unverified."))
        row["timeline"][-1:] = [
            ["24 Dec 2023", "Section 60 of the enacted successor names this Act and provides savings."],
            ["6 Aug 2026", "The Ministry’s parliamentary answer lists commenced provisions. Its list omits section 60."],
            ["21 Aug 2026", "Gazette notification S.O. 4616(E) commences section 3(7) only."],
            ["10 Dec 2026", "The operative date of section 60 remains unverified in this register."]]
        row["sources"].extend([source("Telecommunications Act, sections 1(3), 60 and 61", TELECOM),
                               source("Ministry of Communications, Rajya Sabha answer 2090, part (a)", RAJYA_SABHA),
                               source("S.O. 2408(E), sections appointed for 26 June 2024", "https://egazette.gov.in/WriteReadData/2024/254854.pdf"),
                               source("S.O. 2623(E), sections appointed for 5 July 2024", "https://egazette.gov.in/WriteReadData/2024/255172.pdf"),
                               source("S.O. 3368(E), sections 3(1) and 3(6), 23 June 2026", "https://egazette.gov.in/WriteReadData/2026/273762.pdf#page=2"),
                               source("S.O. 4616(E), section 3(7), 21 August 2026", "https://egazette.gov.in/WriteReadData/2026/275656.pdf#page=2")])
    row = by_id["repeal-119"]
    row.update(kind="Partial statutory repeal", summary="Section 174(1) preserves the Central Excise Act in relation to goods covered by Union List entry 84. The repeal outside that exception is subject to the savings in section 174(2).",
               limits="Classify the goods, period and accrued duty, liability or proceeding before relying on the 1944 Act.")
    row["timeline"][-1] = ["1 Jul 2017", "Section 174 commenced. The exception follows Union List entry 84."]
    row["sources"].extend([source("CGST Act, section 174(1)–(2)", EXCISE), source("India Code commencement dates for CGST Act provisions", CGST)])
    row["related"] = "./constitution.html#conflicts"

    # Surface portal overlap while retaining each directory's separate evidentiary meaning.
    central = [json.loads(line) for line in (DATA / "india_code/central_acts.jsonl").read_text().splitlines()]
    keyed = {(r["act_year"], str(int(r["act_number"]))): r for r in central
             if r["act_number"] and r["act_number"].isdecimal()}
    for prefix, file, serials in [
        ("repeal-", "statute_examples_repeals.tsv", {"30", "37", "92", "119", "198", "417"}),
        ("directory-", "legislative_directory/chronological.tsv", {"502", "519", "670", "751"})]:
        for rec in read_table(file):
            if rec["serial"] not in serials:
                continue
            item = by_id[prefix + rec["serial"]]
            official = keyed.get((rec["year"], rec["act_number"]))
            if official:
                item["sources"].append(source("India Code record for this Act", official["url"]))
                item["timeline"].append(["10 Dec 2026", "Listed in the Central Acts collection. Membership alone does not establish the force of a provision."])
            if prefix == "directory-":
                item["related"] = "./constitution.html#conflicts"
    curated = json.loads((DATA / "issues/curated.json").read_text(encoding="utf-8"))
    # Lead with substantive legal issues. Keep bulk register records in printed order.
    return curated + entries
