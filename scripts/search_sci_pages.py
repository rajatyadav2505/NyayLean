"""Download the complete public positional index, then look up a phrase offline."""
import argparse
from array import array
from base64 import b64decode
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import unicodedata
from urllib.parse import urlsplit
from urllib.request import urlopen


MANIFEST = "a9948e8d9442b58528681b5b716d44049725c92ec98ce5e6a7705944105f0625"
SOURCE = "https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/sci/search/v1/" + MANIFEST
SHARDS = tuple(f"{index:02x}" for index in range(256))
SCOPE = ("Contiguous normalized tokens on one physical PDF page. A page match requires inspection "
         "of the PDF for its speaker, proposition and treatment. Earlier use elsewhere is unknown.")


def token_keys(phrase):
    normalized = unicodedata.normalize("NFKC", phrase).lower()
    text = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in normalized)
    return [hashlib.sha256(t.encode()).hexdigest()[:24] for t in text.split()]


def read_coverage(data):
    coverage = json.loads(data)
    if (coverage.get("format_version") != 1 or coverage["source_manifest_sha256"] != MANIFEST
            or set(coverage["shards"]) != set(SHARDS)):
        raise ValueError("Unexpected source manifest or incomplete shard directory.")
    docs = coverage["documents"]
    start = pages = searchable = 0
    ids = set()
    for doc in docs:
        uri = urlsplit(doc["url"])
        if uri.scheme != "https" or not uri.hostname or not (uri.hostname == "sci.gov.in" or uri.hostname.endswith(".sci.gov.in")):
            raise ValueError("Unexpected official document URL.")
        counts = doc["page_tokens"]
        if (doc["start"] != start or doc["id"] in ids or not isinstance(counts, list)
                or any(type(n) is not int or n < 0 for n in counts)):
            raise ValueError("Inconsistent document or page boundaries.")
        ids.add(doc["id"])
        pages += len(counts)
        searchable += sum(n > 0 for n in counts)
        start += sum(counts)
    if (len(docs), pages, searchable, start) != tuple(coverage[k] for k in
            ("documents_total", "pages_total", "pages_with_text", "tokens_total")):
        raise ValueError("Coverage denominators disagree with page boundaries.")
    return coverage


def checked_shard(data, info):
    if len(data) != info["bytes"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise ValueError("An index shard differs from its published byte length or SHA-256.")


def write_atomic(path, data):
    with NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as output:
        pending = Path(output.name)
        try:
            output.write(data)
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def download(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "shards").mkdir(exist_ok=True)
    with urlopen(SOURCE + "/coverage.json", timeout=60) as stream:
        data = stream.read()
    coverage = read_coverage(data)

    def obtain(prefix):
        path = directory / "shards" / (prefix + ".json")
        info = coverage["shards"][prefix]
        if path.is_file():
            try:
                checked_shard(path.read_bytes(), info)
                return
            except ValueError:
                pass
        with urlopen(SOURCE + "/shards/" + prefix + ".json", timeout=60) as stream:
            body = stream.read()
        checked_shard(body, info)
        write_atomic(path, body)

    with ThreadPoolExecutor(max_workers=6) as workers:
        list(workers.map(obtain, SHARDS))
    write_atomic(directory / "coverage.json", data)
    return {"directory": str(directory), "documents": coverage["documents_total"], "verifiedShards": len(SHARDS)}


def decode(encoded, total):
    positions = array("Q")
    last = partial = shift = 0
    for byte in b64decode(encoded, validate=True):
        partial |= (byte & 127) << shift
        if byte >= 128:
            shift += 7
            if shift > 56:
                raise ValueError("Invalid posting length.")
        else:
            last += partial
            if (positions and not partial) or last >= total:
                raise ValueError("Posting exceeds token boundaries or repeats a position.")
            positions.append(last)
            partial = shift = 0
    if shift:
        raise ValueError("Truncated posting.")
    return positions


def search(directory, phrase, document=None, limit=50, offset=0):
    coverage = read_coverage((directory / "coverage.json").read_bytes())
    keys = token_keys(phrase)
    if not keys or len(keys) > 256 or limit < 1 or offset < 0:
        raise ValueError("Enter 1–256 tokens, a positive limit and a nonnegative offset.")
    docs = coverage["documents"]
    if document and all(d["id"] != document for d in docs):
        raise ValueError("Unknown document ID.")
    postings = {}
    for prefix in sorted({key[:2] for key in keys}):
        raw = (directory / "shards" / (prefix + ".json")).read_bytes()
        checked_shard(raw, coverage["shards"][prefix])
        shard = json.loads(raw)
        for key in {k for k in keys if k.startswith(prefix)}:
            postings[key] = decode(shard.get(key[2:], ""), coverage["tokens_total"])
    sequence = [postings[key] for key in keys]
    anchor = min(range(len(keys)), key=lambda index: len(sequence[index]))
    ends = []
    pages = []
    for doc in docs:
        end = doc["start"]
        for number, count in enumerate(doc["page_tokens"], 1):
            end += count
            if count:
                ends.append(end)
                pages.append((doc, number))
    hits = {}
    for position in sequence[anchor]:
        start = position - anchor
        if start < 0:
            continue
        i = bisect_right(ends, start)
        if i == len(ends) or start + len(keys) > ends[i]:
            continue
        if document and pages[i][0]["id"] != document:
            continue
        for j, candidates in enumerate(sequence):
            if j == anchor:
                continue
            slot = bisect_left(candidates, start + j)
            if slot == len(candidates) or candidates[slot] != start + j:
                break
        else:
            hits[i] = hits.get(i, 0) + 1
    selected = []
    for i in list(hits)[offset:offset + limit]:
        doc, number = pages[i]
        selected.append({"id": doc["id"], "title": doc["title"], "date": doc["date"],
                         "kind": doc["kind"], "citation": doc.get("neutral_citation") or doc.get("case_number"),
                         "page": number, "occurrences": hits[i], "url": doc["url"].split("#")[0] + f"#page={number}",
                         "pdfSha256": doc["sha256"]})
    return {"sourceManifestSha256": MANIFEST, "documentsTotal": len(docs),
            "documentsWithText": coverage["documents_with_text"], "knownPages": coverage["pages_total"],
            "pagesWithText": coverage["pages_with_text"], "pagesWithoutTokens": coverage["pages_total"] - coverage["pages_with_text"],
            "documentsWithUnknownPageCount": sum(not d.get("physical_pages_known", True) for d in docs),
            "extractionErrors": sum(d["status"] == "extraction_error" for d in docs),
            "documentFilter": document, "matchedDocuments": len({pages[i][0]["id"] for i in hits}),
            "matchedPages": len(hits), "occurrences": sum(hits.values()), "offset": offset, "results": selected,
            "attribution": "unreviewed", "scope": SCOPE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="operation", required=True)
    get = actions.add_parser("download", help="verify and cache every public shard; no query is accepted")
    look = actions.add_parser("query", help="read a phrase from stdin and search only local files")
    for child in (get, look):
        child.add_argument("--index-dir", type=Path, required=True)
    look.add_argument("--document", help="optional exact document ID")
    look.add_argument("--limit", type=int, default=50)
    look.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    try:
        if args.operation == "download":
            result = download(args.index_dir)
        else:
            result = search(args.index_dir, sys.stdin.read(), args.document, args.limit, args.offset)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
