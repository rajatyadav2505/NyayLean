#!/usr/bin/env python3
"""Bind the acquired inventories to a small Lean snapshot and verifiable JSONL stream."""

import argparse
import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Callable, Iterator
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "NyayLean" / "Generated" / "Catalogue.lean"
SourceRow = dict[str, object]
Locator = tuple[str, str, str]


@dataclass(frozen=True)
class Inventory:
    name: str
    kind: str
    path: str
    coverage_path: str
    scope: str
    locate: Callable[[SourceRow], Locator]
    count_path: tuple[str, ...] = ()


def field(row: SourceRow, key: str) -> str:
    value = row[key]
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        value = str(value).strip()
        if value:
            return value
    raise ValueError(f"missing or invalid {key!r}")


def listed_record(row: SourceRow) -> Locator:
    return field(row, "id"), field(row, "title"), field(row, "url")


def state_act(row: SourceRow) -> Locator:
    source_id, title, url = listed_record(row)
    scoped = json.dumps([field(row, "jurisdiction"), source_id], ensure_ascii=False, separators=(",", ":"))
    return scoped, title, url


def central_assent(row: SourceRow) -> Locator:
    key = f"{field(row, 'act_year')}-{field(row, 'act_number')}"
    return key, field(row, "title"), field(row, "source_url")


def central_directory_entry(row: SourceRow) -> Locator:
    url = "https://www.legislative.gov.in/static/uploads/2025/06/2a31f28fa8868c99c1f27cf7cb570547.pdf"
    return field(row, "serial"), field(row, "title"), f"{url}#page={field(row, 'pdf_page')}"


def repeal_entry(row: SourceRow) -> Locator:
    url = "https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf"
    return field(row, "serial"), field(row, "act_title"), url


def archive_year(row: SourceRow) -> Locator:
    year = field(row, "year")
    return year, f"Annual archive partition {year}", field(row, "english_index_url")


def archive_member(row: SourceRow) -> Locator:
    year = field(row, "year")
    archive = field(row, "archive")
    filename = field(row, "filename")
    member_key = json.dumps([year, archive, filename], ensure_ascii=False, separators=(",", ":"))
    archive_url = (
        "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
        f"/data/tar/year={quote(year, safe='')}/english/{quote(archive, safe='/')}"
    )
    return member_key, filename, archive_url


def source_rows(inventory: Inventory) -> Iterator[SourceRow]:
    source = ROOT / inventory.path
    opener = gzip.open if source.suffix == ".gz" else open
    fmt = source.name.removesuffix(".gz").rsplit(".", 1)[-1]
    with opener(source, "rt", encoding="utf-8-sig", newline="") as stream:
        if fmt in {"csv", "tsv"}:
            yield from csv.DictReader(stream, delimiter="\t" if fmt == "tsv" else ",")
        elif fmt == "jsonl":
            for line in stream:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{source}: expected a JSON object")
                yield row
        else:
            raise ValueError(f"unsupported input format: {source}")


def normalize(inventory: Inventory) -> Iterator[SourceRow]:
    ids: set[str] = set()
    for i, row in enumerate(source_rows(inventory), 1):
        try:
            record_id, title, url = inventory.locate(row)
            parts = urlsplit(url)
            if parts.scheme not in {"https", "http"} or not parts.hostname:
                raise ValueError(f"invalid source URL: {url!r}")
            if record_id in ids:
                raise ValueError(f"duplicate ID: {record_id!r}")
            ids.add(record_id)
        except (KeyError, ValueError) as error:
            raise ValueError(f"{inventory.path}, record {i}: {error}") from error
        yield dict(collection=inventory.name, id=record_id, title=title, url=url, metadata=row)


def string_literal(value: str) -> str:
    # The strings used in generated Lean are repository-controlled descriptors.
    return json.dumps(value, ensure_ascii=False)


def fingerprint(path: str) -> str:
    digest = hashlib.sha256()
    with (ROOT / path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_count(entry: Inventory) -> int:
    years = Counter()
    count = 0
    for row in normalize(entry):
        count += 1
        if entry.kind == "landmarkListing":
            years[field(row["metadata"], "date")[:4]] += 1
    if entry.count_path:
        coverage = json.loads((ROOT / entry.coverage_path).read_text(encoding="utf-8"))
        # The initial bounded State/UT capture used this longer key.
        if entry.kind == "stateOrUTAct" and "state_ut_records" not in coverage:
            coverage["state_ut_records"] = coverage.get("state_ut_act_records")
        expected = coverage
        for key in entry.count_path:
            if not isinstance(expected, dict) or key not in expected:
                raise ValueError(f"{entry.coverage_path}: missing {'.'.join(entry.count_path)}")
            expected = expected[key]
        if type(expected) is not int or expected != count:
            raise ValueError(f"{entry.path}: read {count} rows, coverage reports {expected!r}")
        if entry.kind == "landmarkListing":
            reported_years = coverage.get("landmark_year_counts")
            if (not isinstance(reported_years, dict)
                    or any(type(n) is not int or n < 0 for n in reported_years.values())
                    or years != Counter(reported_years)):
                raise ValueError(f"{entry.path}: landmark year counts disagree with coverage")
    return count


def render() -> str:
    if len({entry.name for entry in INVENTORIES}) != len(INVENTORIES):
        raise ValueError("duplicate collection identifier")
    rows = []
    for entry in INVENTORIES:
        count = checked_count(entry)
        digest = fingerprint(entry.path)
        coverage_digest = fingerprint(entry.coverage_path)
        name, path, coverage, scope = map(string_literal, (
            entry.name, entry.path, entry.coverage_path, entry.scope
        ))
        rows.append(
            f"  {{ id := {name}, kind := .{entry.kind},\n"
            f"    inventoryPath := {path}, coveragePath := {coverage},\n"
            f"    scope := {scope}, count := {count},\n"
            f'    inventorySha256 := "{digest}",\n'
            f'    coverageSha256 := "{coverage_digest}" }}'
        )
    header = (
        "-- Generated by python3 scripts/catalogue.py --write.\n"
        "import NyayLean.Catalogue.Types\n\n"
        "namespace NyayLean.Catalogue\n\n"
        "def snapshot : List Collection := [\n"
    )
    footer = (
        "\n]\n\n"
        "theorem snapshot_ids_unique : (snapshot.map Collection.id).Nodup := by decide\n\n"
        "end NyayLean.Catalogue\n"
    )
    return header + ",\n".join(rows) + footer


def emit(stream) -> None:
    for entry in INVENTORIES:
        for row in normalize(entry):
            print(json.dumps(row, ensure_ascii=False, separators=(",", ":")), file=stream)


def verify_lean() -> int:
    subprocess.run(["lake", "build", "NyayLean.Catalogue"], cwd=ROOT, check=True)
    command = ["lake", "env", "lean", "--run", "scripts/check_catalogue.lean"]
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, text=True,
                          encoding="utf-8") as process:
        try:
            with process.stdin as stream:
                emit(stream)
        except BrokenPipeError:
            return process.wait() or 1
        return process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate the committed Lean snapshot")
    mode.add_argument("--emit", action="store_true", help="write normalized catalogue JSONL to stdout")
    mode.add_argument("--verify-lean", action="store_true", help="stream every reference through Lean")
    mode.add_argument("--check", action="store_true", help="check source hashes, keys and counts (default)")
    args = parser.parse_args()
    wanted = render()
    if args.write:
        GENERATED.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=GENERATED.parent, delete=False) as tmp:
            tmp.write(wanted)
        os.replace(tmp.name, GENERATED)
        print(f"Updated {GENERATED.relative_to(ROOT)}")
        return 0
    if not GENERATED.is_file() or wanted != GENERATED.read_text(encoding="utf-8"):
        raise ValueError("catalogue snapshot differs from its source files; review changes and run --write")
    if args.emit:
        emit(sys.stdout)
    elif args.verify_lean:
        return verify_lean()
    else:
        print(f"Checked fingerprints and record keys for {len(INVENTORIES)} inventories.")
    return 0


# Keep the collection roster explicit so a missing inventory is an error.
INVENTORIES = (
    Inventory("india-code-central-acts", "centralAct",
              "data/india_code/central_acts.jsonl", "data/india_code/coverage.json",
              "Act item records in India's official DSpace Central Acts collection.", listed_record, ("central_records",)),
    Inventory("india-code-state-acts", "stateOrUTAct",
              "data/india_code/state_acts.jsonl", "data/india_code/coverage.json",
              "State and Union territory Act items with individual source identifiers, by jurisdiction.", state_act, ("state_ut_records",)),
    Inventory("india-code-act-collections", "actCollection",
              "data/india_code/collections.jsonl", "data/india_code/coverage.json",
              "Official Act collection scopes and their reported item counts.", listed_record),
    Inventory("india-code-jurisdictions", "jurisdictionIndex",
              "data/india_code/jurisdictions.jsonl", "data/india_code/coverage.json",
              "Jurisdictional communities of India Code, each an inventory entry point.", listed_record, ("jurisdictions",)),
    Inventory("central-assents-2026", "centralAssent",
              "data/central_acts_2026.tsv", "data/central_acts_2026.md",
              "Documented 2026 Central Act assents with individual government source links.", central_assent),
    Inventory("sci-landmarks", "landmarkListing",
              "data/sci/landmarks.jsonl", "data/sci/coverage.json",
              "Entries acquired from SCI's year-filtered landmark judgment index.", listed_record, ("counts", "landmark")),
    Inventory("sci-latest-judgments", "recentJudgmentListing",
              "data/sci/latest_judgments.jsonl", "data/sci/coverage.json",
              "A bounded snapshot of the latest judgments displayed by SCI.", listed_record, ("counts", "judgment")),
    Inventory("sci-latest-orders", "recentOrderListing",
              "data/sci/latest_orders.jsonl", "data/sci/coverage.json",
              "A bounded snapshot of the latest orders displayed by SCI.", listed_record, ("counts", "order")),
    Inventory("central-directory", "centralDirectoryEntry",
              "data/legislative_directory/chronological.tsv", "data/legislative_directory/coverage.json",
              "Every numbered entry of the Legislative Department chronological list, through its final 2025 row.", central_directory_entry, ("records",)),
    Inventory("repeal-directory", "repealDirectoryEntry",
              "data/statute_examples_repeals.tsv", "data/statute_examples_repeals.md",
              "Legislative Department repeal directory rows by printed serial number.", repeal_entry),
    Inventory("vanga-years", "archivePartition",
              "data/vanga/years.csv", "data/vanga/english_indexes.csv",
              "Annual English archive partitions from the pinned upstream size report.", archive_year),
    Inventory("vanga-english-members", "archiveMember",
              "data/vanga/english_members.csv", "data/vanga/english_indexes.csv",
              "English PDF member names in acquired annual archive indexes.", archive_member),
)

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
