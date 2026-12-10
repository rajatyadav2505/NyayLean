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
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from time import sleep
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

if __package__:
    from .india_code import pages as dspace_pages
else:
    from india_code import pages as dspace_pages

ROOT = Path(__file__).resolve().parents[1]
HANDLE = re.compile(r"(?:^|/)handle/(\d+/\d+)(?:/|$)")
BITSTREAM = re.compile(r"(?:^|/)bitstream/(?:handle/)?(\d+/\d+)/.+\.pdf$", re.I)
HOSTS = {"indiacode.nic.in", "www.indiacode.nic.in", "indiacode.gov.in", "www.indiacode.gov.in"}
GAZETTE_HOSTS = {"egazette.gov.in", "www.egazette.gov.in", "www.mha.gov.in", "bprd.mha.gov.in",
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


def title_words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def check_title_page(path, identity):
    # Read just the opening pages. Require the Act title and the numbered,
    # dated enactment together, so a passing mention far away cannot count.
    result = subprocess.run(["pdftotext", "-f", "1", "-l", "12", "-enc", "UTF-8", str(path), "-"],
                            check=True, capture_output=True, timeout=90)
    words = title_words(result.stdout.decode("utf-8", errors="replace"))
    title = title_words(identity["title"]).removeprefix("the ")
    title = re.sub(r" (?:18|19|20)\d{2}$", "", title)
    number, year = str(identity["act_number"]), str(identity["year"])
    if not title or not number.isdigit() or not re.fullmatch(r"\d{4}", year):
        raise ValueError("insufficient identity data for this official rendition")
    signature = re.compile(r"\b(?:(?:act|central act)(?: no)?|no) "
                           + re.escape(number) + " of " + year + r"\b")
    matched = any(title in words[max(0, m.start()-500):m.end()+500] for m in signature.finditer(words))
    if not matched:
        raise ValueError(f"opening pages do not verify the title and Act {number} of {year}")
    if identity.get("as_on"):
        d = date.fromisoformat(identity["as_on"])
        month = d.strftime("%B").lower()
        stamp = rf"\bas on (?:the )?0?{d.day}(?:st|nd|rd|th)? {month} {d.year}\b"
        if not re.search(stamp, words):
            raise ValueError(f"opening pages do not confirm the reviewed consolidation date {d}")
    return {"title": identity["title"], "act_number": number, "year": year,
            **({"as_on": identity["as_on"]} if identity.get("as_on") else {}),
            "method": "Poppler opening pages, title plus nearby Act number and year"}


def fetch_pdf(url, cache, fetch, refresh, expected=None, identity=None, gazette=False):
    expected = expected or {}
    receipt_path = cache / "urls" / (key_for(url) + ".json")
    prior = read_json(receipt_path)
    if (not refresh and prior.get("url") == url and prior.get("source_metadata", {}) == expected
            and valid_copy(cache, prior)
            and (prior.get("identity") is None or identity is not None and
                 all(str(prior["identity"].get(k, "")) == str(v) for k, v in identity.items()))):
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
                       "bytes": out.tell(), "retrieved_at": timestamp(),
                       "verification": "publisher_checksum" if source_digest else "pdf_structure"}
        with pending.open("rb") as payload:
            payload.seek(max(0, receipt["bytes"] - 2048))
            if b"%%EOF" not in payload.read():
                raise ValueError(f"missing PDF end marker: {url}")
        if differences or gazette:
            receipt["identity"] = check_title_page(pending, identity)
            receipt["verification"] = "official_gazette_title_checked" if gazette else "official_rendition_title_checked"
            if differences:
                receipt["source_metadata_differences"] = differences
                receipt["observed_source_checksum"] = actual_checksum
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
        raise ValueError("no matching original PDF found for the Act")
    documents = []
    for url, metadata in sorted(attachments.items()):
        receipt = fetch_pdf(url, cache, fetch, refresh, expected=metadata)
        documents.append({**receipt, **({"dspace": metadata} if metadata else {})})
    save_json(record_path, {"source": row, "retrieved_at": timestamp(), "discovery": discovery,
                            **({"verified_pagination": True} if paginated else {}),
                            "status": "downloaded", "attachments": documents})
    return "downloaded"


def extract_text(cache, record_id, executable):
    """Keep the page breaks and identify each extracted text by its source PDF hash."""
    record = read_json(cache / "records" / (key_for(record_id) + ".json"))
    destination = cache / "text"
    destination.mkdir(parents=True, exist_ok=True)
    for item in record["attachments"]:
        source_hash = item["sha256"]
        target = destination / (source_hash + ".txt")
        receipt_path = target.with_suffix(".json")
        prior = read_json(receipt_path)
        if (prior.get("pdf_sha256") == source_hash and target.is_file()
                and prior.get("text_sha256") == file_hash(target)):
            continue
        with tempfile.NamedTemporaryFile(dir=destination, delete=False) as handle:
            pending = Path(handle.name)
        try:
            subprocess.run([executable, "-layout", "-enc", "UTF-8",
                            str(cache / "pdf" / (source_hash + ".pdf")), str(pending)],
                           check=True, capture_output=True)
            if not pending.read_bytes().strip():
                raise ValueError(f"PDF {source_hash} has no extractable text; OCR would require separate review")
            receipt = {"pdf_sha256": source_hash, "text_sha256": file_hash(pending),
                       "method": "pdftotext -layout -enc UTF-8", "generated_at": timestamp()}
            os.replace(pending, target)
            save_json(receipt_path, receipt)
        finally:
            pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="destination for PDF objects and retrieval receipts")
    parser.add_argument("--inventory", type=Path, default=ROOT / "data/india_code/central_acts.jsonl")
    parser.add_argument("--id", action="append", help="select an inventory ID, repeatable")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--extract-text", action="store_true", help="also derive searchable, page-broken text with Poppler pdftotext")
    parser.add_argument("--refresh", action="store_true", help="re-read sources and retain both editions if changed")
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between HTTP requests")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.delay < 0:
        parser.error("--limit must be positive and --delay nonnegative")
    extractor = shutil.which("pdftotext") if args.extract_text else None
    if args.extract_text and not extractor:
        parser.error("--extract-text requires the Poppler pdftotext executable")
    opener = build_opener(OfficialRedirect())

    def fetch(url):
        sleep(args.delay)
        return opener.open(Request(validate_official_url(url), headers={"User-Agent": AGENT}), timeout=45)

    selected, observed = set(args.id or []), set()
    downloaded = cached = failed = 0
    with args.inventory.open(encoding="utf-8") as entries:
        for line in entries:
            row = json.loads(line)
            if selected and row["id"] not in selected:
                continue
            observed.add(row["id"])
            failure = args.cache / "failures" / (key_for(row["id"]) + ".json")
            try:
                result = collect(row, args.cache, fetch, args.refresh)
                if extractor:
                    extract_text(args.cache, row["id"], extractor)
                cached += result == "cached"
                downloaded += result == "downloaded"
                failure.unlink(missing_ok=True)
            except (OSError, ValueError, KeyError, HTTPException, subprocess.SubprocessError) as error:
                failed += 1
                save_json(failure, {"source": row, "at": timestamp(), "error": str(error)})
                print(f'{row["id"]}: {error}', file=sys.stderr)
            if args.limit and downloaded + failed + cached >= args.limit:
                break
    if selected - observed:
        print(f"IDs not reached: {sorted(selected - observed)}", file=sys.stderr)
    print(f"{downloaded} Act records downloaded, {cached} verified in cache, {failed} failed.")
    return int(bool(failed or selected - observed))


if __name__ == "__main__":
    sys.exit(main())
