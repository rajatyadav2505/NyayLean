"""Compare an immutable mirror of Central Act PDFs against current India Code ORIGINAL records."""
import argparse
import base64
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from http.client import HTTPException

from act_mirror import MIRROR_REPO, MIRROR_REVISION, MirrorRedirect, retrieve
from act_texts import AGENT, ROOT, OfficialRedirect, dspace_attachments, extract_pdf_text, file_hash, parse_part, save_json

TREE = f"https://huggingface.co/api/datasets/{MIRROR_REPO}/tree/{MIRROR_REVISION}/central"
ERRORS = (OSError, ValueError, KeyError, HTTPException, subprocess.SubprocessError)


def mirror_index(fetch):
    """Index exact (official filename, file size) candidate pairs, keeping all editions."""
    url = TREE + "?recursive=true&limit=1000"
    index = defaultdict(list)
    seen, paths = set(), set()
    ordinary_blobs = 0
    while url:
        if url in seen or urlsplit(url).scheme != "https" or urlsplit(url).netloc != "huggingface.co" or url.split("?")[0] != TREE:
            raise ValueError("The paginated mirror tree returned an unexpected URL")
        seen.add(url)
        with fetch(url) as response:
            entries = json.load(response)
            link = response.headers.get("Link", "")
        if not isinstance(entries, list):
            raise ValueError("Expected a file listing")
        for entry in entries:
            if entry.get("type") != "file" or not entry["path"].lower().endswith(".pdf"):
                continue
            path = PurePosixPath(entry["path"])
            if path.parts[0] != "central" or ".." in path.parts or path in paths:
                raise ValueError("The mirror tree returned an unexpected or duplicate file")
            paths.add(path)
            size = entry.get("size")
            if type(size) is not int or size < 0:
                raise ValueError("The mirror returned an invalid PDF size")
            lfs = entry.get("lfs")
            if lfs is None:
                oid = entry.get("oid")
                if not isinstance(oid, str) or not re.fullmatch("[a-f0-9]{40}", oid):
                    raise ValueError("The mirror returned invalid ordinary Git metadata")
                ordinary_blobs += 1
                candidate = (str(path), "git_blob_sha1", oid)
            else:
                if (not isinstance(lfs, dict) or not isinstance(lfs.get("oid"), str)
                        or not re.fullmatch("[a-f0-9]{64}", lfs["oid"])
                        or type(lfs.get("size")) is not int or lfs["size"] != size):
                    raise ValueError("The mirror returned invalid LFS metadata")
                candidate = (str(path), "lfs_sha256", lfs["oid"])
            index[path.name.casefold(), size].append(candidate)
        next_link = re.search(r'<([^>]+)>;\s*rel="?next"?', link)
        url = next_link[1] if next_link else None
    if not index:
        raise ValueError("No candidate PDF in the pinned mirror tree")
    return index, ordinary_blobs


def check_act(row, dest, index, official, mirror, text_executable):
    item = row["id"]
    result = {"item": item, "listed": [], "source_error": None}
    try:
        assets = dspace_attachments(item, official)
    except ERRORS as error:
        result["source_error"] = str(error)
        return result
    for url, asset in sorted(assets.items()):
        stream = url.split("/")[-2]
        document = {"bitstream": stream, "filename": asset["filename"], "bytes": asset["bytes"]}
        result["listed"].append(document)
        signature = asset.get("checksum", {})
        if signature.get("checkSumAlgorithm", "").lower() != "md5" or not re.fullmatch("[0-9a-fA-F]{32}", signature.get("value", "")):
            document["status"] = "publisher_md5_unavailable"
            continue
        document["publisher_md5"] = signature["value"].lower()
        candidates = index.get((asset["filename"].casefold(), asset["bytes"]), [])
        if not candidates:
            document["status"] = "no_mirror_candidate"
            continue
        errors = []
        for path, object_type, object_id in sorted(candidates):
            selection = dict(title=row["title"], item=item, bitstream=stream, bytes=asset["bytes"],
                             publisher_md5=document["publisher_md5"], mirror_path=path, **{object_type: object_id})
            try:
                receipt = retrieve(selection, dest, official, mirror, current=assets)
            except ERRORS as error:
                errors.append(str(error))
                continue
            document.update(status="publisher_original_verified", sha256=receipt["observed_sha256"], mirror_path=path,
                            mirror_object=receipt["mirror_object"])
            if text_executable:
                try:
                    extract_pdf_text(dest, document["sha256"], text_executable)
                    text = json.loads((dest / "text" / (document["sha256"] + ".json")).read_bytes())
                    document.update(text_sha256=text["text_sha256"], pages=text.get("pages"))
                except ERRORS as error:
                    document["text_error"] = str(error)
            break
        else:
            document.update(status="candidate_verification_failed", errors=errors)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--central-shard", type=parse_part, default=(1, 1))
    p.add_argument("--extract-text", action="store_true")
    args = p.parse_args()
    extractor = shutil.which("pdftotext") if args.extract_text else None
    if args.extract_text and not extractor:
        p.error("--extract-text requires Poppler")
    open_official, open_mirror = build_opener(OfficialRedirect()), build_opener(MirrorRedirect())
    def fetcher(opener, delay):
        def fetch(url):
            request = Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
            sleep(delay)
            for retry in range(3):
                try:
                    return opener.open(request, timeout=60)
                except HTTPError as error:
                    if retry == 2 or error.code not in (429, 500, 502, 503, 504):
                        raise
                    sleep(2 ** (retry+1))
        return fetch
    official, mirror = fetcher(open_official, .4), fetcher(open_mirror, .05)
    index, ordinary_blobs = mirror_index(mirror)
    part, parts = args.central_shard
    root = args.destination
    root.mkdir(parents=True, exist_ok=True)
    source = ROOT / "data/india_code/central_acts.jsonl"
    acts = [json.loads(line) for line in source.read_bytes().splitlines()][part-1::parts]
    statuses = Counter()
    complete = partial = without = unavailable = text_failed = 0
    ledger = root / "originals.jsonl"
    with ledger.open("w", encoding="utf-8") as out:
        for row in acts:
            record = check_act(row, root, index, official, mirror, extractor)
            docs = record["listed"]
            verified = sum(doc["status"] == "publisher_original_verified" for doc in docs)
            text_failed += sum("text_error" in doc for doc in docs)
            statuses.update(d["status"] for d in docs)
            if record["source_error"]:
                unavailable += 1
            elif verified and verified == len(docs):
                complete += 1
            elif verified:
                partial += 1
            else:
                without += 1
            out.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            out.flush()
    pdfs = list((root / "pdf").glob("*.pdf"))
    texts = list((root / "text").glob("*.txt"))
    summary = {"part": f"{part}/{parts}", "inventory_sha256": file_hash(source), "mirror_repo": MIRROR_REPO,
               "mirror_revision": MIRROR_REVISION, "pinned_mirror_pdf_paths": sum(map(len, index.values())),
               "ordinary_git_blob_pdf_paths": ordinary_blobs,
               "attempted_acts": len(acts), "all_originals_verified": complete, "some_originals_verified": partial,
               "no_original_verified": without, "source_errors": unavailable, "attachment_outcomes": dict(statuses),
               "distinct_pdfs_in_shard": len(pdfs), "pdf_bytes_in_shard": sum(path.stat().st_size for path in pdfs),
               "texts_in_shard": len(texts), "text_bytes_in_shard": sum(path.stat().st_size for path in texts),
               "text_errors": text_failed, "ledger_sha256": file_hash(ledger)}
    save_json(root / "summary.json", summary)
    # Public retrieval metadata can outlive the workflow artifact. These chunks
    # contain only JSONL receipts and source gaps, never document bytes.
    packed = base64.b64encode(gzip.compress(ledger.read_bytes(), mtime=0)).decode()
    for offset in range(0, len(packed), 8000):
        print(f"NYAYLEAN_ORIGINAL_LEDGER {offset//8000} {packed[offset:offset+8000]}")
    print("NYAYLEAN_ORIGINAL_SUMMARY " + json.dumps(summary, sort_keys=True))
    return int(bool(unavailable or statuses["candidate_verification_failed"] or text_failed))


if __name__ == "__main__":
    sys.exit(main())
