"""Verify a bounded register of independently published government editions of Central Acts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

if __package__:
    from .act_ocr import extract_scan
    from .act_texts import ROOT, fetch_pdf, file_hash
    from .state_act_selection import jsonl, read_rows
    from .state_mirror_repair import fetcher
else:
    from act_ocr import extract_scan
    from act_texts import ROOT, fetch_pdf, file_hash
    from state_act_selection import jsonl, read_rows
    from state_mirror_repair import fetcher

INVENTORY = ROOT / "data/india_code/central_acts.jsonl"
REGISTER = ROOT / "data/act_texts/official_alternates.json"
INSTITUTES = {"www.iima.ac.in", "iima.ac.in", "www.iimj.ac.in", "iimj.ac.in", "iimv.ac.in"}
ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def publisher_url(url):
    p = urlsplit(url)
    host = p.hostname or ""
    if (p.scheme != "https" or p.username or p.password or p.port not in (None, 443) or p.fragment
            or not (host.endswith((".gov.in", ".nic.in")) or host in INSTITUTES)):
        raise ValueError("unexpected publisher URL: " + url)
    return url


class PublisherRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, publisher_url(newurl))


def words(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s).casefold())


def proof(text, source, logical, pdfpage):
    clauses = source.get("clauses", logical["clauses"])
    normalized = words(text)
    required = [logical["printed_title"], *clauses]
    out = {}
    for name in ("number_markers", "date_markers"):
        found = next((m for m in source.get(name, logical[name]) if words(m) in normalized), None)
        if not found:
            return None
        out[name.removesuffix("_markers")] = found
    return {"page": pdfpage, "printed_title": logical["printed_title"], **out, "provision_markers": clauses} if all(
        words(token) and words(token) in normalized for token in required) else None


def read_pdf(file):
    if shutil.which("pdftotext") and shutil.which("pdfinfo"):
        info = subprocess.run(["pdfinfo", str(file)], capture_output=True, text=True, check=True, timeout=40).stdout
        m = re.search(r"^Pages:\s+(\d+)", info, re.M)
        if not m:
            raise ValueError("PDF page count unavailable")
        pages = int(m[1])
        text = subprocess.run(["pdftotext","-layout","-enc","UTF-8",str(file),"-"],capture_output=True,check=True,timeout=100).stdout.decode()
        texts = text.split("\f")
        if texts and not texts[-1].strip():
            texts.pop()
        if len(texts) != pages:
            raise ValueError("native text boundaries differ from physical PDF pages")
        method = "Poppler pdftotext"
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(file)
            texts = [(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:
            raise ValueError("native PDF reader unavailable or unreadable: " + str(exc)) from exc
        pages = len(texts)
        method = "pypdf native page text"
    if not texts or not 1 <= pages:
        raise ValueError("empty source document")
    return pages, texts, method


def check_source(source, logical, destination, fetch):
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        stage = Path(folder)
        candidate = fetch_pdf(publisher_url(source["url"]), stage, fetch, refresh=True)
        publisher_url(candidate["final_url"])
        sha = candidate["sha256"]
        pdf = stage / "pdf" / (sha + ".pdf")
        count, texts, method = read_pdf(pdf)
        pages = [n for n in source["pages"] if 1 <= n <= count]
        match = None
        for n in pages:
            if evidence := proof(texts[n-1], source, logical, n):
                match = {**evidence, "method": method}
                break
        if not match and all(shutil.which(x) for x in ("pdftoppm", "pdfinfo", "tesseract")):
            for n in pages:
                ocr = stage / "verification.txt"
                extract_scan(pdf, ocr, "eng", first_page=n, last_page=n)
                if evidence := proof(ocr.read_text(), source, logical, n):
                    match = {**evidence, "method":"English OCR of the cited physical page"}
                    break
        if not match:
            raise ValueError("title, Act number/year, date and operative text did not match on the cited physical page(s)")
        first, last = source.get("act_pages", [1, count])
        if not 1 <= first <= match["page"] <= last <= count:
            raise ValueError("invalid range for this Act in the source PDF")
        if source.get("end_marker") and words(source["end_marker"]) not in words(texts[last-1]):
            raise ValueError("the last page of the Act in the source volume failed its boundary check")
        section = texts[first-1:last]
        if sum(len(words(s)) for s in section) < 40 * len(section) and shutil.which("tesseract"):
            ocr = stage / "body.txt"
            try:
                extract_scan(pdf, ocr, "eng", first_page=first, last_page=last)
                section = ocr.read_text().split("\f")
                method = "Tesseract English OCR"
            except ERRORS:
                pass
        text = "\f".join(section).strip("\f").encode("utf-8")
        target = destination / "pdf" / pdf.name
        target.parent.mkdir(exist_ok=True)
        pdf.replace(target)
        result = {"item": logical["item"], "title": logical["inventory_title"], "printed_title": logical["printed_title"],
                  "act_number": logical["act_number"], "enactment_year": logical["enactment_year"],
                  "assent_date": logical["date"], "date_description": logical.get("date_description", "date printed on the enactment"),
                  "publisher": source["publisher"], "scope": source["scope"], "source_url": source["url"],
                  "final_url": candidate["final_url"], "pdf_sha256": sha, "pdf_bytes": candidate["bytes"], "pdf_pages": count,
                  "act_page_range": [first, last], "page_evidence": [match], "method": "official_alternative_edition",
                  "dspace_original_verified": False, "retrieved_at": candidate["retrieved_at"]}
        if text.strip():
            textpath = destination / "text" / (sha + ".txt")
            textpath.parent.mkdir(exist_ok=True)
            textpath.write_bytes(text)
            result.update(text_sha256=hashlib.sha256(text).hexdigest(), text_bytes=len(text), text_method=method,
                          text_pages_with_content=sum(bool(s.strip()) for s in section))
        return result


def run(destination, fetch):
    inventory = {r["id"]:r for r in read_rows(INVENTORY)}
    registry = json.loads(REGISTER.read_bytes())
    rows = registry["acts"]
    if registry["schema"] != 1 or len(rows) != len({r["item"] for r in rows}):
        raise ValueError("invalid alternate edition registry")
    destination.mkdir(parents=True, exist_ok=True)
    results = []
    for logical in rows:
        item = inventory[logical["item"]]
        if (item["title"] != logical["inventory_title"] or item["act_year"] != logical["enactment_year"] or
                item["act_number"] != logical["act_number"] or item["enactment_date_as_catalogued"] != logical["date"]):
            raise ValueError("registered Act identity differs from bound source inventory: "+item["id"])
        failures = []
        for source in logical["editions"]:
            try:
                success = check_source(source, logical, destination, fetch)
            except ERRORS as exc:
                failures.append({"url":source["url"], "error":str(exc)})
                continue
            success["prior_source_attempts"] = failures
            results.append(success)
            break
        else:
            results.append({"item":item["id"], "title":item["title"],"method":"unverified",
                            "dspace_original_verified":False,"attempts":failures})
    content = jsonl(results)
    (destination/"editions.jsonl").write_bytes(content)
    verified = [r for r in results if r["method"] == "official_alternative_edition"]
    summary = dict(run_id=int(os.environ.get("GITHUB_RUN_ID","0")), run_attempt=int(os.environ.get("GITHUB_RUN_ATTEMPT","1")),
                   inventory_sha256=file_hash(INVENTORY), registry_sha256=file_hash(REGISTER),
                   editions_sha256=hashlib.sha256(content).hexdigest(), requested=len(rows), verified_acts=len(verified),
                   distinct_verified_pdf_objects=len({r["pdf_sha256"] for r in verified}),
                   unresolved_items=[r["item"] for r in results if r["method"]=="unverified"])
    (destination/"coverage.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary), flush=True)
    return len(verified) != len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    args = parser.parse_args()
    sys.exit(run(args.destination, fetcher(build_opener(PublisherRedirect()),0.4)))
