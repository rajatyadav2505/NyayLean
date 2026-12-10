"""Cache the PDFs attached to official India Code Act records in a local directory.

Receipts identify editions and candidates by URL and bytes. A retrieved
attachment still needs legal review for language, consolidation and applicability.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from time import sleep
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.response import addinfourl
from uuid import UUID

if __package__:
    from .act_identity import match_pages
    from .act_ocr import extract_scan
    from .india_code import pages as dspace_pages
else:
    from act_identity import match_pages
    from act_ocr import extract_scan
    from india_code import pages as dspace_pages

ROOT = Path(__file__).resolve().parents[1]
HANDLE = re.compile(r"(?:^|/)handle/(\d+/\d+)(?:/|$)")
BITSTREAM = re.compile(r"(?:^|/)bitstream/(?:handle/)?(\d+/\d+)/.+\.pdf$", re.I)
HOSTS = {"indiacode.nic.in", "www.indiacode.nic.in", "indiacode.gov.in", "www.indiacode.gov.in"}
GAZETTE_HOSTS = {"egazette.gov.in", "www.egazette.gov.in", "mha.gov.in", "www.mha.gov.in", "bprd.mha.gov.in",
                 "www.cdtihyd.gov.in", "nsb.dgma.gov.in", "www.dgshipping.gov.in"}
AGENT = "NyayLean/0.1 (public Act research; https://github.com/rajatyadav2505/NyayLean)"


def validate_official_url(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS | GAZETTE_HOSTS or parts.username or parts.port not in (None, 443):
        raise ValueError(f"unexpected official Act URL: {url}")
    return url


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_official_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class NoOriginalPDF(ValueError):
    """The completed official attachment listing had no matching PDF."""


class Attachments(HTMLParser):
    def __init__(self, page, handle):
        super().__init__(convert_charrefs=True)
        self.page = page
        self.handle = handle
        self.urls = set()

    def add(self, href):
        if not href:
            return
        url = urldefrag(urljoin(self.page, href.strip()))[0]
        parts = urlsplit(url)
        match = BITSTREAM.search(unquote(parts.path))
        if parts.hostname in HOSTS and match and match.group(1) == self.handle:
            self.urls.add(validate_official_url(url.replace(" ", "%20")))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        for key in ("href", "src", "data", "data-src"):
            self.add(attrs.get(key))
        if tag == "meta" and attrs.get("name", "").lower() == "citation_pdf_url":
            self.add(attrs.get("content"))
        # Some India Code templates use a window.open action for the PDF icon.
        for href in re.findall(r"""['"]([^'"]*/bitstream/[^'"]+?)['"]""", attrs.get("onclick", "")):
            self.add(href)


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def key_for(value):
    return hashlib.sha256(value.encode()).hexdigest()


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_json(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as handle:
        pending = Path(handle.name)
        try:
            json.dump(record, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def valid_copy(cache, receipt):
    digest = receipt.get("sha256", "")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        return False
    path = cache / "pdf" / f"{digest}.pdf"
    return path.is_file() and path.stat().st_size == receipt.get("bytes") and file_hash(path) == digest


def check_title_page(path, identity, ocr_languages=None):
    # Long amendment tables can push the enacting heading past the first dozen pages.
    pages = subprocess.run(["pdftotext", "-f", "1", "-l", "60", "-enc", "UTF-8", str(path), "-"],
                           check=True, capture_output=True, timeout=90).stdout.decode("utf-8", errors="replace")
    try:
        return {**match_pages(pages, identity), "method": "Poppler opening-page identity"}
    except ValueError:
        if not ocr_languages:
            raise
    # Render the opening pages afresh for scans and defective embedded fonts.
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "heading.txt"
        for first, last in ((1, 2), (3, 6)):
            if first > 1 and source_pages <= 2:
                break
            info = extract_scan(path, target, ocr_languages, first_page=first, last_page=last)
            source_pages = info["source_pages"]
            try:
                result = match_pages(target.read_text(encoding="utf-8"), identity)
            except ValueError:
                continue
            return {**result, "matched_page": first + result["matched_page"] - 1,
                    "method": "rasterized opening-page identity", "ocr": info}
    raise ValueError(f"native and rasterized opening pages did not verify Act {identity['act_number']} of {identity['year']}")


def fetch_pdf(url, cache, fetch, refresh, expected=None, identity=None, gazette=False,
              ocr_languages=None, prior_cache=None):
    args = dict(expected=expected, identity=identity, gazette=gazette, ocr_languages=ocr_languages)
    if prior_cache and not refresh:
        previous = read_json(prior_cache / "urls" / (key_for(url) + ".json"))
        if (previous.get("url") == url and previous.get("source_metadata", {}) == (expected or {})
                and previous.get("retrieved_at") and valid_copy(prior_cache, previous)):
            def restored(link):
                # The same current attachment is being checked. Feed its pinned
                # bytes through the full current format, checksum and identity checks.
                saved = prior_cache / "pdf" / (previous["sha256"] + ".pdf")
                return addinfourl(saved.open("rb"), {"Content-Length": str(saved.stat().st_size)},
                                  validate_official_url(previous.get("final_url", link)))
            try:
                return receive_pdf(url, cache, restored, False, **args,
                                   retrieved_at=previous["retrieved_at"])
            except (ValueError, OSError, subprocess.SubprocessError):
                pass
    return receive_pdf(url, cache, fetch, refresh, **args)


def receive_pdf(url, cache, fetch, refresh, expected=None, identity=None, gazette=False,
                ocr_languages=None, retrieved_at=None):
    expected = expected or {}
    receipt_path = cache / "urls" / (key_for(url) + ".json")
    prior = read_json(receipt_path)
    if (not refresh and prior.get("url") == url and prior.get("source_metadata", {}) == expected
            and valid_copy(cache, prior)):
        if prior.get("identity") is None:
            return prior
        if identity is not None:
            if not all(str(prior["identity"].get(k, "")) == str(v) for k, v in identity.items()):
                prior["identity"] = check_title_page(cache / "pdf" / (prior["sha256"] + ".pdf"),
                                                     identity, ocr_languages)
                save_json(receipt_path, prior)
            return prior
    pdfs = cache / "pdf"
    pdfs.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=pdfs, delete=False) as out:
        pending = Path(out.name)
    try:
        with fetch(url) as response, pending.open("wb") as out:
            sha = hashlib.sha256()
            check = expected.get("checksum", {})
            algorithm = check.get("checkSumAlgorithm", "").lower().replace("-", "")
            source_digest = hashlib.new(algorithm) if algorithm else None
            head = response.read(1024)
            if not head.startswith(b"%PDF-"):
                raise ValueError(f"{url} did not return a PDF")
            sha.update(head)
            if source_digest:
                source_digest.update(head)
            out.write(head)
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                sha.update(chunk)
                if source_digest:
                    source_digest.update(chunk)
                out.write(chunk)
            length = response.headers.get("Content-Length")
            if length is not None and out.tell() != int(length):
                raise ValueError(f"truncated PDF: {url}")
            differences = []
            if expected.get("bytes", out.tell()) != out.tell():
                differences.append(f"DSpace size mismatch: expected {expected['bytes']}, received {out.tell()}")
            actual_checksum = source_digest.hexdigest() if source_digest else None
            if source_digest and actual_checksum != check["value"].lower():
                differences.append(f"DSpace checksum mismatch: expected {check['value']}, received {actual_checksum}")
            if differences and not identity:
                raise ValueError(f"{url}: {'; '.join(differences)}")
            receipt = {"source_metadata": expected, "url": url, "final_url": response.geturl(), "sha256": sha.hexdigest(),
                       "bytes": out.tell(), "retrieved_at": retrieved_at or timestamp(),
                       **({"revalidated_at": timestamp(), "retrieval": "prior artifact bytes"}
                          if retrieved_at is not None else {}),
                       "verification": "publisher_checksum" if source_digest else "pdf_structure"}
        with pending.open("rb") as payload:
            payload.seek(max(0, receipt["bytes"] - 2048))
            if b"%%EOF" not in payload.read():
                raise ValueError(f"missing PDF end marker: {url}")
        if differences:
            receipt["source_metadata_differences"] = differences
            receipt["observed_source_checksum"] = actual_checksum
        if differences or gazette:
            try:
                receipt["identity"] = check_title_page(pending, identity, ocr_languages)
            except (ValueError, subprocess.SubprocessError) as error:
                # Preserve the exact delivered bytes for human inspection without
                # attaching an unverified title or scan to the legal corpus.
                review = cache / "review"
                target = review / "pdf" / (receipt["sha256"] + ".pdf")
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(pending, target)
                receipt.update(verification="identity_unverified", expected_identity=identity,
                               review_reason=str(error))
                save_json(review / "receipts" / key_for(url) / (receipt["sha256"] + ".json"), receipt)
                raise
            receipt["verification"] = "official_gazette_title_checked" if gazette else "official_rendition_title_checked"
        os.replace(pending, pdfs / (receipt["sha256"] + ".pdf"))
        version = cache / "editions" / key_for(url) / (receipt["sha256"] + ".json")
        if not version.is_file():
            save_json(version, receipt)
        save_json(receipt_path, receipt)
        return receipt
    finally:
        pending.unlink(missing_ok=True)


def collection_pages(endpoint, key, fetch):
    def fetch_json(url):
        with fetch(url) as response:
            return json.load(response)

    yield from dspace_pages(endpoint, key, 100, fetch_json)


def dspace_attachments(item, fetch):
    api = "https://indiacode.gov.in/server/api/core"
    attachments = {}
    for bundle in collection_pages(f"{api}/items/{UUID(item)}/bundles", "bundles", fetch):
        if bundle["name"] != "ORIGINAL":
            continue
        endpoint = f"{api}/bundles/{UUID(bundle['uuid'])}/bitstreams"
        for asset in collection_pages(endpoint, "bitstreams", fetch):
            if asset.get("bundleName") != "ORIGINAL" or not asset["name"].lower().endswith(".pdf"):
                continue
            link = asset["_links"]["content"]["href"]
            if link != f"{api}/bitstreams/{UUID(asset['uuid'])}/content":
                raise ValueError(f"unexpected DSpace content link: {link}")
            attachments[link] = {"filename": asset["name"], "bytes": asset["sizeBytes"],
                                 "checksum": asset.get("checkSum", {})}
    return attachments


def item_id(page):
    parts = urlsplit(page)
    if parts.hostname in {"indiacode.gov.in", "www.indiacode.gov.in"}:
        match = re.fullmatch(r"/items/([a-fA-F0-9-]+)/?", parts.path)
        if match:
            return str(UUID(match.group(1)))
    return None


def discover(row, page, fetch):
    item = item_id(page)
    if item:
        attachments = dspace_attachments(item, fetch)
        edition = row.get("reviewed_edition")
        if edition is None:
            return attachments, "India Code item, ORIGINAL bundle and PDF bitstreams"
        url = edition["pdf_url"]
        if url not in attachments:
            raise ValueError("reviewed edition is missing from the Act's ORIGINAL bundle")
        metadata = attachments[url]
        if metadata["bytes"] != edition["bytes"] or metadata["checksum"] != edition["checksum"]:
            raise ValueError("the source metadata differs from the reviewed edition")
        return {url: metadata}, "Reviewed PDF in the Act's ORIGINAL bundle"
    match = HANDLE.search(urlsplit(page).path)
    if not match:
        raise ValueError(f"no India Code Act handle or item UUID in {page}")
    parser = Attachments(page, match.group(1))
    if row.get("pdf_url"):
        parser.add(row["pdf_url"])
        if not parser.urls:
            raise ValueError("explicit PDF does not match the India Code handle")
        description = "specified edition URL"
    else:
        with fetch(page) as response:
            parser.page = response.geturl()
            parser.feed(response.read().decode(response.headers.get_content_charset() or "utf-8", "replace"))
        parser.close()
        description = "PDF links to this handle on the Act detail page"
    return {url: {} for url in parser.urls}, description


def collect(row, cache, fetch, refresh):
    page = validate_official_url(row.get("detail_url") or row["url"])
    record_path = cache / "records" / (key_for(row["id"]) + ".json")
    prior = read_json(record_path)
    # Earlier receipts can contain valid PDFs from an incomplete API page sequence.
    paginated = item_id(page) is not None
    if (not refresh and prior.get("source") == row and prior.get("attachments")
            and not prior.get("allow_official_renditions")
            and (not paginated or prior.get("verified_pagination") is True)
            and all(valid_copy(cache, item) for item in prior["attachments"])):
        return "cached"
    attachments, discovery = discover(row, page, fetch)
    if not attachments:
        if paginated:
            raise NoOriginalPDF("the completed Act attachment listing contains no original PDF")
        raise ValueError("the legacy Act page contains no matching PDF link")
    documents = []
    for url, metadata in sorted(attachments.items()):
        receipt = fetch_pdf(url, cache, fetch, refresh, expected=metadata)
        documents.append({**receipt, **({"dspace": metadata} if metadata else {})})
    save_json(record_path, {"source": row, "retrieved_at": timestamp(), "discovery": discovery,
                            **({"verified_pagination": True} if paginated else {}),
                            "status": "downloaded", "attachments": documents})
    return "downloaded"


def collect_official(row, cache, fetch, refresh, ocr_languages=None, prior_cache=None):
    """Keep a source-checked rendition distinct from a matching publisher checksum."""
    page = validate_official_url(row["url"])
    if item_id(page) is None:
        return collect(row, cache, fetch, refresh)
    path = cache / "records" / (key_for(row["id"]) + ".json")
    prior = read_json(path)
    if (not refresh and prior.get("source") == row and prior.get("status") == "downloaded"
            and prior.get("allow_official_renditions") and prior.get("attachments")
            and all(valid_copy(cache, item) for item in prior["attachments"])):
        return "cached"
    reviewed = row.get("reviewed_edition", {})
    gazette = row.get("gazette_edition", {})
    identity = {"title": gazette.get("title") or row["title"],
                "jurisdiction": row.get("jurisdiction", "unspecified"),
                "act_number": gazette.get("act_number") or row.get("act_number", ""),
                "year": gazette.get("year") or row.get("act_year", "")}
    if row.get("enactment_date_as_catalogued"):
        identity["enactment_date"] = row["enactment_date_as_catalogued"]
    if row.get("hindi_title"):
        identity["hindi_title"] = row["hindi_title"]
    if reviewed:
        identity["language"] = "en"
    if reviewed.get("as_on"):
        identity["as_on"] = reviewed["as_on"]
    attempts, unresolved, documents = [], [], []
    errors = (OSError, ValueError, KeyError, HTTPException, subprocess.SubprocessError)
    if reviewed:
        # These URLs, source lengths and checksums were independently resolved
        # from each specific Act's ORIGINAL bundle when this edition was pinned.
        original = reviewed["pdf_url"]
        if not re.fullmatch(r"https://indiacode\.gov\.in/server/api/core/bitstreams/[\da-f-]{36}/content", original):
            raise ValueError("invalid pinned DSpace original")
        attachments = {original: {"bytes": reviewed["bytes"], "checksum": reviewed["checksum"]}}
        discovery = "pinned official ORIGINAL bitstream"
    else:
        try:
            attachments, discovery = discover(row, page, fetch)
        except errors as error:
            if not gazette:
                raise
            attempts.append({"url": page, "error": str(error)})
            unresolved.append(page)
            attachments, discovery = {}, "official item attachments unavailable"
    if not attachments and not gazette:
        raise NoOriginalPDF("the completed Act attachment listing contains no original PDF")
    for original, metadata in sorted(attachments.items()):
        stream_id = UUID(original.split("/")[-2])
        mirrors = [original, f"https://indiacode.gov.in/bitstreams/{stream_id}/download"]
        if reviewed and row.get("legacy_pdf_url"):
            mirrors.append(row["legacy_pdf_url"])
        for url in mirrors:
            try:
                # The legacy source can qualify as a mirror only if its bytes match.
                allowed_identity = None if url == row.get("legacy_pdf_url") else identity
                if allowed_identity is not None and metadata.get("filename"):
                    allowed_identity = {**identity, "official_filename": metadata["filename"]}
                item = fetch_pdf(url, cache, fetch, refresh, metadata, identity=allowed_identity,
                                 ocr_languages=ocr_languages, prior_cache=prior_cache)
                documents.append({**item, "original_url": original})
                break
            except errors as error:
                attempts.append({"url": url, "error": str(error)})
        else:
            unresolved.append(original)
    if not documents and gazette:
        # Verify the identity of the as-enacted edition independently. It can
        # satisfy the Act-text request but cannot satisfy a consolidation request.
        gazette_identity = {key: gazette[key] for key in ("title", "act_number", "year")}
        for url in gazette["urls"]:
            try:
                if urlsplit(url).hostname not in GAZETTE_HOSTS:
                    raise ValueError("unrecognized Gazette publisher")
                item = fetch_pdf(url, cache, fetch, refresh, identity=gazette_identity, gazette=True, prior_cache=prior_cache)
                documents.append({**item, "edition": gazette["label"]})
                discovery = "reviewed alternate official Gazette edition as enacted"
                break
            except errors as error:
                attempts.append({"url": url, "error": str(error)})
    if not documents:
        raise ValueError("no verified PDF for this Act: " + json.dumps(attempts, ensure_ascii=False))
    status = "partial" if unresolved and not documents[0].get("edition") else "downloaded"
    save_json(path, {"source": row, "retrieved_at": timestamp(), "discovery": discovery,
                     "allow_official_renditions": True, "attachments": documents,
                     "unresolved_originals": unresolved, "attempt_errors": attempts, "status": status})
    return status


def parse_part(value):
    try:
        index, count = map(int, value.split("/"))
        if 1 <= index <= count:
            return index, count
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("part must have the form 1/12 through 12/12")


def extract_pdf_text(cache, source_hash, executable, ocr_languages=None, force_ocr=False):
    destination = cache / "text"
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / (source_hash + ".txt")
    receipt_path = target.with_suffix(".json")
    prior = read_json(receipt_path)
    if (prior.get("pdf_sha256") == source_hash and "pages" in prior and target.is_file()
            and (not force_ocr or prior.get("ocr"))
            and (not ocr_languages or not prior.get("ocr") or prior["ocr"].get("languages") == ocr_languages)
            and prior.get("text_sha256") == file_hash(target)):
        return
    with tempfile.NamedTemporaryFile(dir=destination, delete=False) as handle:
        pending = Path(handle.name)
    try:
        subprocess.run([executable, "-layout", "-enc", "UTF-8",
                        str(cache / "pdf" / (source_hash + ".pdf")), str(pending)],
                       check=True, capture_output=True)
        method = {"method": "pdftotext -layout -enc UTF-8"}
        if force_ocr or not pending.read_bytes().strip():
            if not ocr_languages:
                raise ValueError("no extractable text; OCR would require separate review")
            method = {"method": "page-by-page OCR", "ocr": extract_scan(
                cache / "pdf" / (source_hash + ".pdf"), pending, ocr_languages)}
        pages = pending.read_text(encoding="utf-8").split("\f")
        if pages and not pages[-1].strip():
            pages.pop()
        blank = [i for i, page in enumerate(pages, 1) if not page.strip()]
        receipt = {"pdf_sha256": source_hash, "text_sha256": file_hash(pending),
                   "pages": len(pages), "pages_with_text": len(pages) - len(blank),
                   "pages_without_text": blank, **method, "generated_at": timestamp()}
        os.replace(pending, target)
        save_json(receipt_path, receipt)
    finally:
        pending.unlink(missing_ok=True)


def extract_text(cache, record_id, executable, ocr_languages=None):
    """Try every attachment, even when one language edition needs OCR."""
    record = read_json(cache / "records" / (key_for(record_id) + ".json"))
    problems = []
    for item in record["attachments"]:
        digest = item["sha256"]
        failure = cache / "text_failures" / (digest + ".json")
        try:
            identity_ocr = item.get("identity", {}).get("ocr", {})
            extract_pdf_text(cache, digest, executable, ocr_languages or identity_ocr.get("languages"),
                             force_ocr=bool(identity_ocr))
            failure.unlink(missing_ok=True)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            problems.append(f"{digest}: {error}")
            save_json(failure, {"pdf_sha256": digest, "source_url": item.get("url"),
                                "observed_at": timestamp(), "error": str(error)})
    if problems:
        raise ValueError(" | ".join(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="destination for PDF objects and retrieval receipts")
    parser.add_argument("--inventory", type=Path, default=ROOT / "data/india_code/central_acts.jsonl")
    parser.add_argument("--id", action="append", help="select an inventory ID, repeatable")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--part", type=parse_part, default=(1, 1), metavar="INDEX/TOTAL",
                        help="process one deterministic interleaved shard of the inventory")
    parser.add_argument("--allow-official-renditions", action="store_true",
                        help="separately classify official renditions after independent title-page identity checks")
    parser.add_argument("--extract-text", action="store_true", help="also derive searchable, page-broken text with Poppler pdftotext")
    parser.add_argument("--ocr-languages", metavar="LANGS",
                        help="OCR image-only PDFs with available Tesseract packs, e.g. eng+hin (implies --extract-text)")
    parser.add_argument("--prior-cache", type=Path, help="revalidate PDF bytes from a separate prior shard artifact")
    parser.add_argument("--allow-source-gaps", action="store_true",
                        help="allow a verified empty ORIGINAL listing in the exit status while counting the gap")
    parser.add_argument("--refresh", action="store_true", help="re-read sources and retain both editions if changed")
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between HTTP requests")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.delay < 0:
        parser.error("--limit must be positive and --delay nonnegative")
    if args.prior_cache:
        previous = read_json(args.prior_cache / "summary.json")
        if (not args.allow_official_renditions or args.prior_cache.resolve() == args.cache.resolve()
                or previous.get("inventory_sha256") != file_hash(args.inventory)
                or previous.get("part") != f"{args.part[0]}/{args.part[1]}"):
            parser.error("--prior-cache requires a separate matching inventory/shard and --allow-official-renditions")
    if args.ocr_languages:
        args.extract_text = True
        if not all(re.fullmatch(r"(?:script/)?[A-Za-z0-9_][A-Za-z0-9_-]*", model)
                   for model in args.ocr_languages.split("+")):
            parser.error("invalid OCR language pack selection")
        if not all(shutil.which(name) for name in ("pdfinfo", "pdftoppm", "tesseract")):
            parser.error("OCR requires pdfinfo, pdftoppm and tesseract")
    extractor = shutil.which("pdftotext") if args.extract_text else None
    if (args.extract_text or args.allow_official_renditions) and not shutil.which("pdftotext"):
        parser.error("text extraction and official rendition review require Poppler pdftotext")
    opener = build_opener(OfficialRedirect())

    def fetch(url):
        sleep(args.delay)
        request = Request(validate_official_url(url), headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
        for retry in range(3):
            try:
                return opener.open(request, timeout=30)
            except HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or retry == 2:
                    raise
                retry_after = error.headers.get("Retry-After", "")
                sleep(min(30, int(retry_after)) if retry_after.isdigit() else 2 ** retry)

    gazettes = {}
    if args.allow_official_renditions:
        seeds = ROOT / "data/act_texts/selected_editions.jsonl"
        gazettes = {entry["id"]: entry["gazette_edition"] for entry in
                    (json.loads(line) for line in seeds.read_text().splitlines()) if "gazette_edition" in entry}
    selected, observed = set(args.id or []), set()
    downloaded = cached = partial = failed = text_failed = empty_listing = 0
    part, parts = args.part
    outcome_counts = {}
    with args.inventory.open(encoding="utf-8") as entries:
        for index, line in enumerate(entries):
            if index % parts != part - 1:
                continue
            row = json.loads(line)
            if row["id"] in gazettes and "gazette_edition" not in row:
                row["gazette_edition"] = gazettes[row["id"]]
            if selected and row["id"] not in selected:
                continue
            observed.add(row["id"])
            failure = args.cache / "failures" / (key_for(row["id"]) + ".json")
            try:
                if args.allow_official_renditions:
                    result = collect_official(row, args.cache, fetch, args.refresh, args.ocr_languages, args.prior_cache)
                else:
                    result = collect(row, args.cache, fetch, args.refresh)
                cached += result == "cached"
                downloaded += result == "downloaded"
                partial += result == "partial"
                record = read_json(args.cache / "records" / (key_for(row["id"]) + ".json"))
                for attachment in record["attachments"]:
                    label = attachment.get("verification", "pdf_structure")
                    outcome_counts[label] = outcome_counts.get(label, 0) + 1
                failure.unlink(missing_ok=True)
                if extractor:
                    try:
                        extract_text(args.cache, row["id"], extractor, args.ocr_languages)
                    except (OSError, ValueError, subprocess.SubprocessError) as error:
                        text_failed += 1
                        save_json(failure, {"source": row, "stage": "text", "at": timestamp(), "error": str(error)})
            except (OSError, ValueError, KeyError, HTTPException, subprocess.SubprocessError) as error:
                failed += 1
                no_attachment = isinstance(error, NoOriginalPDF)
                empty_listing += int(no_attachment)
                save_json(failure, {"source": row, "stage": "pdf",
                                    "category": "empty_source_listing" if no_attachment else "retrieval_or_verification_failed",
                                    "at": timestamp(), "error": str(error)})
                print(f'{row["id"]}: {error}', file=sys.stderr)
            if args.limit and len(observed) >= args.limit:
                break
    if selected - observed:
        print(f"IDs not reached: {sorted(selected - observed)}", file=sys.stderr)
    pdfs = list((args.cache / "pdf").glob("*.pdf"))
    texts = list((args.cache / "text").glob("*.txt"))
    review = list((args.cache / "review/pdf").glob("*.pdf"))
    summary = {"part": f"{part}/{parts}", "inventory_sha256": file_hash(args.inventory),
               "attempted_records": len(observed), "downloaded_records": downloaded, "cached_records": cached,
               "partially_downloaded_records": partial, "pdf_failures": failed, "text_failures": text_failed,
               "records_with_empty_source_listing": empty_listing,
               "review_only_pdf_objects": len(review), "review_only_pdf_bytes": sum(f.stat().st_size for f in review),
               "attachment_checks": outcome_counts, "unique_pdfs_in_cache": len(pdfs),
               "pdf_bytes_in_cache": sum(f.stat().st_size for f in pdfs), "texts_in_cache": len(texts),
               "text_bytes_in_cache": sum(f.stat().st_size for f in texts), "missing_selection": sorted(selected - observed)}
    save_json(args.cache / "summary.json", summary)
    print(json.dumps(summary, sort_keys=True))
    blocking_failures = failed - empty_listing if args.allow_source_gaps else failed
    return int(bool(blocking_failures or partial or text_failed or selected - observed))


if __name__ == "__main__":
    sys.exit(main())
