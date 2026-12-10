"""Verify collected PDF bytes and export the public SCI per-document receipts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from sci import MAX_PDF, NAMES, pdf_bytes, sci_url


def audit(archive, source, out):
    rows = [json.loads(line) for name in NAMES.values()
            for line in (source / (name + ".jsonl")).read_text().splitlines()]
    expected = {row["id"]: row for row in rows}
    if not expected or len(expected) != len(rows):
        raise ValueError("Missing or duplicate input records")
    receipts, verified = {}, {}
    with ZipFile(archive) as bundle:
        entries = bundle.namelist()
        if len(set(entries)) != len(entries) or entries.count("downloads.jsonl") != 1:
            raise ValueError("Archive member list or retrieval log is ambiguous")
        for line in bundle.read("downloads.jsonl").splitlines():
            report = json.loads(line)
            key = report["id"]
            if key not in expected or key in receipts or report["status"] != "downloaded":
                raise ValueError(f"Missing, duplicate, unknown or unresolved document: {key}")
            digest, filename = report["sha256"], report["file"]
            if filename != digest + ".pdf" or not sci_url(report["url"]):
                raise ValueError(f"Invalid file identity or origin for {key}")
            if digest not in verified:
                entry = bundle.getinfo(filename)
                if entry.file_size > MAX_PDF:
                    raise ValueError(f"Oversized document: {key}")
                data = bundle.read(entry)
                if not pdf_bytes(data) or hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"PDF validation failed for {key}")
                verified[digest] = (len(data), data.find(b"%PDF-", 0, 1030))
            size, offset = verified[digest]
            if size != report["bytes"] or offset != report["pdf_header_offset"]:
                raise ValueError(f"Size or header offset disagrees for {key}")
            receipts[key] = dict(id=key, kind=expected[key]["kind"], url=report["url"],
                                 bytes=size, sha256=digest, pdf_header_offset=offset)
    if receipts.keys() != expected.keys():
        raise ValueError("Some pinned record IDs lack a verified original")
    if set(n for n in entries if n.endswith(".pdf")) != {d + ".pdf" for d in verified}:
        raise ValueError("Unaccounted PDF member in artifact")
    out.mkdir(parents=True)
    with (out / "documents.jsonl").open("w", encoding="utf-8") as dest:
        for row in rows:
            dest.write(json.dumps(receipts[row["id"]], ensure_ascii=False, separators=(",", ":")) + "\n")
    return {"verified_records": len(receipts), "by_kind": dict(Counter(r["kind"] for r in receipts.values())),
            "distinct_pdf_hashes": len(verified), "distinct_pdf_bytes": sum(v[0] for v in verified.values()),
            "with_header_preamble": sum(r["pdf_header_offset"] > 0 for r in receipts.values()),
            "public_manifest_sha256": hashlib.sha256((out / "documents.jsonl").read_bytes()).hexdigest()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--run", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--artifact", required=True)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--repository", required=True)
    opts = p.parse_args()
    if hashlib.file_digest(opts.archive.open("rb"), "sha256").hexdigest() != opts.archive_sha256:
        raise SystemExit("GitHub artifact ZIP digest differs from published receipt")
    summary = audit(opts.archive, opts.source, opts.out)
    summary.update(source_run=opts.run, source_commit=opts.commit, artifact_id=opts.artifact,
                   artifact_sha256=opts.archive_sha256,
                   artifact_url=f"https://github.com/{opts.repository}/actions/runs/{opts.run}/artifacts/{opts.artifact}")
    (opts.out / "coverage.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
