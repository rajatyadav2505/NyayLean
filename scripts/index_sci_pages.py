#!/usr/bin/env python3
"""Index the verified Supreme Court PDFs by token position and physical page."""
import argparse
import base64
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
from zipfile import ZipFile

from sci import MAX_PDF, NAMES, pdf_bytes, sci_url


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tokens(text):
    normalized = unicodedata.normalize("NFKC", text).lower()
    start = None
    for i, char in enumerate(normalized):
        if unicodedata.category(char)[0] in "LMN":
            if start is None:
                start = i
        elif start is not None:
            yield normalized[start:i]
            start = None
    if start is not None:
        yield normalized[start:]


def delta_bytes(number):
    result = bytearray()
    while number >= 128:
        result.append((number & 127) | 128)
        number >>= 7
    result.append(number)
    return result


def write_json(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path.write_bytes(data)
    return {"bytes": len(data), "sha256": digest(data)}


def read_objects(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def checked_sources(source):
    source_rows = [r for name in NAMES.values() for r in read_objects(source / f"{name}.jsonl")]
    receipts_dir = source / "receipts"
    manifest = receipts_dir / "documents.jsonl"
    coverage = json.loads((receipts_dir / "coverage.json").read_text())
    if digest(manifest.read_bytes()) != coverage["public_manifest_sha256"]:
        raise ValueError("Supreme Court receipt manifest checksum differs")
    receipts = read_objects(manifest)
    ids = [r["id"] for r in receipts]
    if len(set(ids)) != len(ids) or len(ids) != coverage["verified_records"] or ids != [r["id"] for r in source_rows]:
        raise ValueError("Receipt identities, order or count disagree with the listings")
    for record, receipt in zip(source_rows, receipts):
        if (record["kind"] != receipt["kind"] or not sci_url(receipt["url"])
                or not re.fullmatch(r"[a-f0-9]{64}", receipt["sha256"])
                or not 0 < receipt["bytes"] <= MAX_PDF):
            raise ValueError(f"Invalid source receipt for {record['id']}")
    return source_rows, receipts, coverage


def extract_pages(path):
    """Count physical PDF pages independently of whether they contain searchable text."""
    try:
        info = subprocess.run(["pdfinfo", str(path)], capture_output=True, check=True, timeout=120).stdout
        count = int(re.search(rb"(?m)^Pages:\s+(\d+)\s*$", info)[1])
        if count < 1:
            raise ValueError("PDF has zero pages")
    except (subprocess.SubprocessError, TypeError, ValueError):
        return [], False, "pdfinfo_failed"
    try:
        data = subprocess.run(["pdftotext", "-enc", "UTF-8", "-eol", "unix", str(path), "-"],
                              capture_output=True, check=True, timeout=400).stdout
        pages = data.decode("utf-8").split("\f")
        if pages[-1] == "":
            pages.pop()
        if len(pages) != count:
            return [""] * count, True, "extracted_page_count_differs"
        return pages, True, None
    except (subprocess.SubprocessError, UnicodeDecodeError):
        return [""] * count, True, "pdftotext_failed"


def index(source, out, *, archive=None, pdf_dir=None, extract=extract_pages):
    rows, receipts, coverage = checked_sources(source)
    if (archive is None) == (pdf_dir is None):
        raise ValueError("Select one verified archive or PDF directory")
    if out.exists():
        raise ValueError(f"Output already exists: {out}")
    docs, positions, previous = [], {}, {}
    cursor = 0
    with ExitStack() as stack:
        temp = Path(stack.enter_context(TemporaryDirectory()))
        pdf = temp / "source.pdf"
        bundle = None
        if archive:
            with archive.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != coverage["artifact_sha256"]:
                    raise ValueError("Archive differs from published GitHub ZIP digest")
            bundle = stack.enter_context(ZipFile(archive))
            if len(bundle.namelist()) != len(set(bundle.namelist())):
                raise ValueError("Duplicate ZIP member")
        for row, receipt in zip(rows, receipts):
            key = receipt["sha256"]
            name = key + ".pdf"
            if bundle:
                if bundle.getinfo(name).file_size != receipt["bytes"]:
                    raise ValueError(f"Wrong ZIP member size: {name}")
                data = bundle.read(name)
            else:
                path = pdf_dir / name
                if path.stat().st_size != receipt["bytes"]:
                    raise ValueError(f"Wrong PDF size: {name}")
                data = path.read_bytes()
            if (digest(data) != key or not pdf_bytes(data)
                    or data.find(b"%PDF-", 0, 1030) != receipt["pdf_header_offset"]):
                raise ValueError(f"Unverified PDF payload: {name}")
            pdf.write_bytes(data)
            pages, counted, error = extract(pdf)
            doc = {k: row.get(k, "") for k in ("id", "kind", "title", "date", "case_number", "neutral_citation")}
            doc.update(url=receipt["url"], sha256=key, start=cursor, page_tokens=[],
                       physical_pages_known=counted)
            for page in pages:
                start = cursor
                for term in tokens(page):
                    if term not in positions:
                        positions[term] = bytearray()
                    positions[term].extend(delta_bytes(cursor - previous.get(term, 0)))
                    previous[term] = cursor
                    cursor += 1
                doc["page_tokens"].append(cursor - start)
            doc["status"] = "extraction_error" if error else ("indexed" if cursor > doc["start"] else "no_text")
            if error:
                doc["error"] = error
            docs.append(doc)

    (out / "shards").mkdir(parents=True)
    shards = {f"{n:02x}": {} for n in range(256)}
    for term, postings in positions.items():
        key = digest(term.encode("utf-8"))[:24]
        shard = shards[key[:2]]
        if key[2:] in shard:
            raise ValueError("Token hash collision in this corpus")
        shard[key[2:]] = base64.b64encode(postings).decode("ascii")
    shard_hashes = {prefix: write_json(out / "shards" / f"{prefix}.json", shard)
                    for prefix, shard in shards.items()}
    info = {
        "format_version": 1, "source_manifest_sha256": coverage["public_manifest_sha256"],
        "source_run": coverage["source_run"], "source_artifact_sha256": coverage["artifact_sha256"],
        "documents_total": len(docs), "documents_with_text": sum(d["status"] == "indexed" for d in docs),
        "documents_by_status": dict(Counter(d["status"] for d in docs)),
        "documents_with_unknown_page_count": sum(not d["physical_pages_known"] for d in docs),
        "pages_total": sum(len(d["page_tokens"]) for d in docs),
        "pages_with_text": sum(n > 0 for d in docs for n in d["page_tokens"]),
        "tokens_total": cursor, "distinct_tokens": len(positions), "documents": docs, "shards": shard_hashes,
        "normalization": "Unicode NFKC, lowercase, runs of letters/marks/numbers; page-local.",
        "unicode_version": unicodedata.unidata_version,
        "pdftotext_version": subprocess.run(["pdftotext", "-v"], capture_output=True, check=True)
                                 .stderr.decode("utf-8").splitlines()[0],
    }
    write_json(out / "coverage.json", info)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--archive", type=Path)
    group.add_argument("--pdf-dir", type=Path)
    args = parser.parse_args()
    result = index(args.source, args.out, archive=args.archive, pdf_dir=args.pdf_dir)
    print(json.dumps({k: v for k, v in result.items() if k not in ("documents", "shards")}, indent=2))
