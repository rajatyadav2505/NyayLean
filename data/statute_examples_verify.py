"""Reconcile the two enacted repeal schedules with the official repeal directory."""

import csv
from pathlib import Path
import re


DATA = Path(__file__).resolve().parent
SCHEDULES = DATA.parent / "NyayLean" / "Statutes" / "Schedules.lean"
EXPECTED = {"first2023": (35, 2023), "second2023": (41, 2023), "first2025": (71, 2025)}
# These exact source variants are preserved in the TSV. The Lean title follows
# the enacted schedule, which spells them out slightly differently.
DIRECTORY_TITLES = {
    ("1974", "28"): "The Coal Mines (Conservation and Development) Act",
    ("1976", "100"): "The Metal Corporation (Nationalisation and Miscellaneous Provision) Act",
    ("1982", "71"): "The Andhra scientific Company Limited (Acquisition and Transfer of Undertaking) Act",
}


def normalized(title):
    return re.sub("[^a-z0-9]", "", title.lower())


def verify():
    with (DATA / "statute_examples_repeals.tsv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    expected_serials = [n for n in range(1, 1726) if n != 1712]
    if [int(row["serial"]) for row in rows] != expected_serials:
        raise ValueError("Directory serials differ from the printed sequence")
    index = {(row["year"], row["act_number"]): row for row in rows}
    if len(index) != len(rows) or any(not row["act_title"] or not row["repealed_by"] for row in rows):
        raise ValueError("Duplicate Act identifier or missing title or repealer")

    source = SCHEDULES.read_text(encoding="utf-8")
    seen = set()
    for name, (count, year) in EXPECTED.items():
        start = source.index(f"def {name} : List ScheduledAct := [")
        end = source.index("\n]", start)
        acts = re.findall(r'^  ⟨(\d+), (\d+), "([^"]+)"⟩,?$', source[start:end], re.M)
        if len(acts) != count:
            raise ValueError(f"{name} has {len(acts)} Acts, expected {count}")
        for act_year, number, title in acts:
            key = (act_year, number)
            record = index[key]
            if key in seen:
                raise ValueError(f"Duplicate scheduled Act {key}")
            seen.add(key)
            citation = record["repealed_by"]
            expected_citations = {
                f"The Repealing and Amending Act, {year} (Act No. 37 of {year})",
                f"Rep., Act 37 of {year}",
            }
            if key in DIRECTORY_TITLES:
                expected_citations = {"Rep., Act 23 of 2023"}
            if citation not in expected_citations:
                raise ValueError(f"Different repealing instrument for {key}")
            if normalized(record["act_title"]) != normalized(DIRECTORY_TITLES.get(key, title)):
                raise ValueError(f"Different Act title for {key}")
    print(f"Verified {len(rows)} directory entries and {len(seen)} scheduled Act identities.")
    print("Three known citation conflicts with the 2023 Act: serials 672, 733 and 834.")


if __name__ == "__main__":
    verify()
