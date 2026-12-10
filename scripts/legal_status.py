"""Source-backed status flags for particular enactments and provisions."""
import csv
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REPEAL_DIRECTORY = "https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf"
INDIA_CODE = "https://www.indiacode.nic.in/bitstream/123456789/"
GCA = INDIA_CODE + "2328/1/189710.pdf#page=9"
SCHEDULE_TEXTS = {
    "first2023": ("First Schedule", "2023", INDIA_CODE + "19719/1/A202337.pdf"),
    "second2023": ("Second Schedule", "2023", INDIA_CODE + "19719/1/A202337.pdf"),
    "first2025": ("First Schedule", "2025", INDIA_CODE + "22046/1/A2025-37.pdf"),
}
CITATION_CONFLICTS = {"672", "733", "834"}

# These qualifications and source locators accompany the dated replacement rows in Lean.
TRANSITIONS = {
    (1898, 6): (
        "Earlier postal rules, orders and notifications can continue for matters covered by the new Act, to the extent consistent with it, until superseded.",
        (("Post Office Act, section 16", INDIA_CODE + "20064/1/A2023-43.pdf#page=6"),
         ("Commencement notification S.O. 2352(E)", "https://egazette.gov.in/WriteReadData/2024/254753.pdf"))),
    (1860, 45): (
        "Section 358(2)(c) and (e) preserve specified penalties incurred under the IPC and proceedings to pursue them. A proceeding may begin after repeal.",
        (("Bharatiya Nyaya Sanhita, section 358", INDIA_CODE + "20062/1/a2023-45.pdf#page=108"),
         ("Commencement notification S.O. 850(E)", "https://www.mha.gov.in/files/whats_new_documents/BhartiyaNyayaSanhita_24022024.pdf"))),
    (1974, 2): (
        "Section 531(2)(a) preserves the former procedure for the same appeal, application, trial, inquiry or investigation pending immediately before commencement.",
        (("Bharatiya Nagarik Suraksha Sanhita, section 531", INDIA_CODE + "21920/1/the_bharatiya_nagarik_suraksha_sanhita%2C_2023.pdf#page=172"),
         ("Commencement notification S.O. 848(E)", "https://www.mha.gov.in/sites/default/files/BharatiyaNagarikSurakshaSanhita_24022024.pdf"))),
    (1872, 1): (
        "Section 170(2) preserves the former evidence law for a listed matter pending immediately before commencement, including a proceeding.",
        (("Bharatiya Sakshya Adhiniyam, section 170", INDIA_CODE + "20063/1/aa202347.pdf#page=51"),
         ("Commencement notification S.O. 849(E)", "https://www.mha.gov.in/sites/default/files/BharatiyaSakshyaAdhiniyam_24022024.pdf"))),
    (1961, 43): (
        "Check the tax year and the savings in section 536(2). Its amended clause (h) addresses later inclusion of specified benefits under the former head of income.",
        (("Income-tax Act, 2025, section 536", "https://egazette.gov.in/WriteReadData/2025/265620.pdf#page=491"),
         ("Finance Act, 2026, section 122", "https://egazette.gov.in/WriteReadData/2026/271439.pdf#page=65"))),
    (1891, 18): (
        "Section 16(2) preserves specified earlier certificates, liabilities and proceedings. Check the certificate date and the matter for which it is used.",
        (("Bankers’ Books Evidence Act, 2026, section 16", "https://financialservices.gov.in/sites/default/files/Act-Policies/2026-11/Bankers-Books-Evidence-Act--2026.pdf#page=6"),
         ("Government commencement notice", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2309122&lang=1&reg=3"))),
}

GENERIC_LIMIT = "Check the repealing provision, its commencement and any savings for earlier rights, liabilities or proceedings."
AMENDMENT_LIMIT = ("For an amending enactment, an operative express insertion, substitution or omission in a Central Act or Regulation "
                   "can survive under General Clauses Act section 6A, unless a different intention appears.")


def table(path):
    with (DATA / path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def source(title, url):
    return {"title": title, "url": url}


def lean_rows(module, declaration):
    """Read the flat literal rows already used by the statutory models."""
    text = (ROOT / module).read_text(encoding="utf-8")
    start = text.index("def " + declaration + " : List ")
    start = text.index(":= [\n", start) + len(":= [\n")
    end = text.index("\n]", start)
    for line in text[start:end].splitlines():
        line = line.strip().removesuffix(",")
        if not (line.startswith("⟨") and line.endswith("⟩")):
            raise ValueError(f"Unrecognized row in {module} {declaration}")
        yield json.loads("[" + line[1:-1] + "]")


def dated_transitions():
    entries = {}
    for title, year, number, successor, section, day in lean_rows("NyayLean/Statutes.lean", "replacements"):
        limit, sources = TRANSITIONS[year, number]
        when = date.fromisoformat(day)
        entries[str(year), str(number)] = {
            "kind": "Repealed by statute", "title": title,
            "provision": f"{successor}, section {section}",
            "summary": f"{successor} repealed this enactment on {when.day} {when:%B %Y}.",
            "limits": limit, "sources": [source(*pair) for pair in sources],
        }
    return entries


def enacted_schedules():
    acts = {}
    for name, citation in SCHEDULE_TEXTS.items():
        for year, number, title in lean_rows("NyayLean/Statutes/Schedules.lean", name):
            key = str(year), str(number)
            if key in acts:
                raise ValueError(f"Duplicate repeal schedule identity: {key}")
            acts[key] = (title, *citation)
    return acts


def repeal_entries():
    schedules = enacted_schedules()
    transitions = dated_transitions()
    for row in table("statute_examples_repeals.tsv"):
        serial, title = row["serial"], row["act_title"]
        key = row["year"], row["act_number"]
        directory = source(f"Legislative Department repeal directory, serial {serial}", REPEAL_DIRECTORY)
        flag = dict(id=f"repeal-{serial}", category="outdated", kind="Repeal recorded", title=title,
                    provision=row["repealed_by"], summary="The Legislative Department lists this enactment under the cited repealing instrument.",
                    limits=GENERIC_LIMIT, sources=[directory])
        if key in transitions:
            flag.update(transitions.pop(key))
            flag["sources"].append(directory)
        elif key == ("1944", "1"):
            flag.update(kind="Partial repeal", title="Central Excise Act, 1944",
                        provision="Central Goods and Services Tax Act, 2017, section 174",
                        summary="Section 174(1) expressly excludes goods within Union List entry 84 from its repeal of the Central Excise Act.",
                        limits="Identify the goods and the relevant date. Section 174(2) separately preserves specified earlier effects and proceedings.",
                        sources=[source("CGST Act, section 174(1)–(2)", INDIA_CODE + "15689/5/A2017-12.pdf#page=114"), directory])
        elif key in schedules:
            enacted_title, schedule, year, url = schedules.pop(key)
            citation = f"Repealing and Amending Act, {year} (Act 37 of {year})"
            day = "17 December 2023" if year == "2023" else "20 December 2025"
            flag.update(kind="Repealed by statute", title=enacted_title, provision=f"{citation}, section 2, {schedule}",
                        summary=f"Section 2 repealed this enactment on {day} under the {schedule}.",
                        limits="Section 4 saves specified earlier legal effects. Check the right, liability or proceeding at issue.",
                        sources=[source(f"{citation}, sections 2 and 4 and {schedule}", url), directory])
            if serial in CITATION_CONFLICTS:
                flag["summary"] += " The directory prints Act 23 of 2023. The enacted First Schedule identifies Act 37 of 2023."
        if "amendment" in flag["title"].casefold():
            flag["limits"] += " " + AMENDMENT_LIMIT
            flag["sources"].append(source("General Clauses Act, section 6A", GCA))
        yield flag
    if schedules or transitions.keys() != {("1891", "18")}:
        raise ValueError("Statutory models and the repeal directory no longer reconcile")
    yield {"id": "bankers-books-evidence-1891", "category": "outdated", **transitions["1891", "18"]}


def chronological_entries():
    coverage = json.loads((DATA / "legislative_directory/coverage.json").read_text(encoding="utf-8"))
    notes = {str(row["serial"]): row for row in coverage["specific_notes"]}
    for row in table("legislative_directory/chronological.tsv"):
        annotation = row["directory_annotation"]
        if annotation == "unassessed":
            continue
        serial = row["serial"]
        provision = f'Act {row["act_number"]} of {row["year"]}'
        directory = source(f'Chronological list, page {row["pdf_page"]}, serial {serial}',
                           coverage["url"] + "#page=" + row["pdf_page"])
        sources = [directory]
        if annotation == "source_marks_spent":
            kind, summary = "Marked spent", "The Legislative Department marks this enactment as spent in its chronological list."
            limits = "The directory gives no individual end date or mechanism here. Check the original duration, extensions and savings for the relevant period."
        else:
            note = notes[serial]
            kind = {"source_notes_repeal": "Repeal recorded", "source_notes_invalidation": "Act struck down",
                    "source_notes_partial_invalidation": "Provision partly invalid"}[annotation]
            summary = note["detail"]
            limits = {
                "source_notes_repeal": GENERIC_LIMIT,
                "source_notes_invalidation": "This ruling addresses the named enactment. Check the operative order for its effect on earlier matters.",
                "source_notes_partial_invalidation": "Suspension remains subject to the conditions in NDPS Act section 37. Other provisions require separate analysis.",
            }[annotation]
            if annotation == "source_notes_partial_invalidation":
                provision += ", section 32A · judicial suspension of sentence"
                summary = "Dadu v State of Maharashtra struck down the section 32A restriction on the appellate court’s power to suspend a convicted person’s sentence."
            if note["authority_url"] != directory["url"]:
                label = "Parliamentary committee report, paragraph 2.49" if serial == "296" else "Supreme Court decision"
                sources.insert(0, source(label, note["authority_url"]))
            if serial == "670":
                summary = "On 25 September 2014 the Supreme Court struck down the National Tax Tribunal Act in Madras Bar Association v Union of India."
                sources.insert(0, source("Madras Bar Association v Union of India, Supreme Court judgment (PRS copy)",
                                         "https://prsindia.org/files/bills_acts/bills_parliament/2014/National_Tax_Tribunal_Judgement_2014.pdf"))
        yield dict(id=f"directory-{serial}", category="outdated", kind=kind, title=row["title"],
                   provision=provision, summary=summary, limits=limits, sources=sources)


def outdated_entries():
    return [*repeal_entries(), *chronological_entries()]
