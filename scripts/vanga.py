"""Index English judgment archive members and fetch the matching annual tar files."""
import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


HERE = Path(__file__).resolve().parents[1] / "data" / "vanga"
REVISION = "8288a29e57de4586d78610da85f1681b471e7b52"
SIZES_BLOB = "8ffa9ddf374fbb5a95ec4daa020a8939973a31ca"
BUCKET = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
YEAR_FIELDS = ("year", "reported_gib", "metadata_parquet_url", "english_index_url")
MEMBER_FIELDS = ("year", "archive", "filename")
INDEX_FIELDS = ("year", "file_count", "source_updated_at", "index_sha256", "members_sha256")


def annual_sizes(path):
    raw = path.read_bytes()
    blob = b"blob " + str(len(raw)).encode() + b"\0" + raw
    if hashlib.sha1(blob).hexdigest() != SIZES_BLOB:
        raise ValueError(f"{path} differs from dataset_sizes.csv at {REVISION}")
    for row in csv.DictReader(io.StringIO(raw.decode())):
        if row["Year"] == "TOTAL":
            continue
        year, size = int(row["Year"]), Decimal(row["Size (GB)"])
        yield {
            "year": year,
            "reported_gib": str(size),
            "metadata_parquet_url": f"{BUCKET}/metadata/parquet/year={year}/metadata.parquet",
            "english_index_url": f"{BUCKET}/data/tar/year={year}/english/english.index.json",
        }


def canonical_hash(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def basename(value, suffix):
    if not isinstance(value, str) or not value.endswith(suffix) or any(
        c in value for c in ("/", "\\", "\0", "\r", "\n")
    ):
        raise ValueError(f"Invalid archive name or member {value!r}")
    return value


def parse_index(index, year):
    if index["archive_type"] != "english" or index["year"] != year:
        raise ValueError(f"Wrong index for English judgments in {year}")
    members = []
    archives = set()
    for part in index["parts"]:
        archive = basename(part["name"], ".tar")
        if archive in archives or len(part["files"]) != part["file_count"]:
            raise ValueError(f"Invalid archive or part count in {year}: {archive}")
        archives.add(archive)
        for filename in part["files"]:
            members.append((archive, basename(filename, ".pdf")))
    members.sort()
    if len(set(members)) != len(members) or len(members) != index["file_count"]:
        raise ValueError(f"Duplicate member or inconsistent file_count in {year}")
    lock = (year, len(members), index["updated_at"], canonical_hash(index), canonical_hash(members))
    return members, lock


def writer(handle, columns):
    result = csv.writer(handle, lineterminator="\n")
    result.writerow(columns)
    return result


def build(destination, mirror):
    """Publish a complete new snapshot in one rename. Older snapshots stay usable."""
    if destination.exists():
        raise ValueError(f"Choose a new snapshot directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / "catalog"
        staged.mkdir()
        shutil.copyfile(HERE / "dataset_sizes.csv", staged / "dataset_sizes.csv")
        with (staged / "years.csv").open("w", newline="", encoding="utf-8") as years, \
             (staged / "english_members.csv").open("w", newline="", encoding="utf-8") as entries, \
             (staged / "english_indexes.csv").open("w", newline="", encoding="utf-8") as locks:
            year_writer = csv.DictWriter(years, fieldnames=YEAR_FIELDS, lineterminator="\n")
            year_writer.writeheader()
            member_writer = writer(entries, MEMBER_FIELDS)
            lock_writer = writer(locks, INDEX_FIELDS)
            for partition in annual_sizes(staged / "dataset_sizes.csv"):
                year = partition["year"]
                if mirror is None:
                    with urlopen(partition["english_index_url"], timeout=60) as response:
                        index = json.load(response)
                else:
                    index = json.loads((mirror / f"english-{year}.json").read_bytes())
                members, lock = parse_index(index, year)
                year_writer.writerow(partition)
                member_writer.writerows((year, *member) for member in members)
                lock_writer.writerow(lock)
        check(staged)
        staged.rename(destination)


def read_rows(snapshot, name, fields):
    with (snapshot / name).open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"Unexpected columns in {name}")
        return list(reader)


def check(snapshot):
    expected_years = [
        {key: str(value) for key, value in row.items()}
        for row in annual_sizes(snapshot / "dataset_sizes.csv")
    ]
    if read_rows(snapshot, "years.csv", YEAR_FIELDS) != expected_years:
        raise ValueError("Annual partitions differ from the pinned size report")
    by_year = defaultdict(list)
    for row in read_rows(snapshot, "english_members.csv", MEMBER_FIELDS):
        by_year[row["year"]].append((basename(row["archive"], ".tar"), basename(row["filename"], ".pdf")))
    locks = read_rows(snapshot, "english_indexes.csv", INDEX_FIELDS)
    years = [row["year"] for row in expected_years]
    if [row["year"] for row in locks] != years or set(by_year) - set(years):
        raise ValueError("Inconsistent lock or unexpected member partition")
    for lock in locks:
        year = lock["year"]
        members = by_year[year]
        if members != sorted(set(members)) or len(members) != int(lock["file_count"]):
            raise ValueError(f"Wrong member order, uniqueness or count for {year}")
        if canonical_hash(members) != lock["members_sha256"]:
            raise ValueError(f"Member digest mismatch for {year}")
    print(f"{len(years)} English index partitions, {sum(map(len, by_year.values()))} archive members")
    return by_year


def verify_archive(path, expected):
    with tarfile.open(path, "r:") as archive:
        names = [member.name for member in archive if member.isfile()]
    if sorted(names) != sorted(expected):
        raise ValueError(f"{path} no longer matches the snapshot. Build a fresh inventory.")


def fetch_pdfs(snapshot, destination, years):
    by_year = check(snapshot)
    selected = sorted(set(years or by_year))
    if set(selected) - set(by_year):
        raise ValueError("Requested year outside the English inventory")
    for year in selected:
        archives = defaultdict(list)
        for archive, filename in by_year[year]:
            archives[archive].append(filename)
        for archive, names in archives.items():
            path = destination / f"year={year}" / "english" / archive
            if path.exists():
                verify_archive(path, names)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"{BUCKET}/data/tar/year={year}/english/{quote(archive)}"
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                pending = Path(handle.name)
            try:
                with urlopen(url, timeout=120) as response, pending.open("wb") as handle:
                    shutil.copyfileobj(response, handle)
                verify_archive(pending, names)
                os.replace(pending, path)
            finally:
                pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    build_parser = subs.add_parser("build", help="build a new snapshot from the live S3 indexes")
    build_parser.add_argument("destination", type=Path)
    build_parser.add_argument("--mirror", type=Path, help="offline source directory with english-YYYY.json snapshots")
    check_parser = subs.add_parser("check", help="verify checked-in rows against their locks offline")
    check_parser.add_argument("--snapshot", type=Path, default=HERE)
    fetch_parser = subs.add_parser("fetch-pdfs", help="retrieve and check tar files against a snapshot")
    fetch_parser.add_argument("destination", type=Path)
    fetch_parser.add_argument("--snapshot", type=Path, default=HERE)
    fetch_parser.add_argument("--year", action="append", help="repeat to select years, default is all years")
    args = parser.parse_args()
    if args.command == "build":
        build(args.destination, args.mirror)
    elif args.command == "check":
        check(args.snapshot)
    else:
        fetch_pdfs(args.snapshot, args.destination, args.year)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, tarfile.TarError) as error:
        sys.exit(str(error))
