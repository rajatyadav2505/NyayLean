"""Index public SCI listings or download the full judgments they link to.

python3 scripts/sci.py index --out /tmp/sci-snapshot
python3 scripts/sci.py download --out /tmp/sci-pdfs [--collection all] [--browser]
The optional browser fallback needs Playwright and its Chromium installation.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, parse_qsl, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

HOME = "https://www.sci.gov.in/"
LANDMARKS = HOME + "landmark-judgment-summaries/"
DATA = Path(__file__).resolve().parents[1] / "data" / "sci"
NAMES = {"landmark": "landmarks", "judgment": "latest_judgments", "order": "latest_orders"}
UPLOAD = re.compile(r"^(.*?)\s+-\s+(.*?)\s*-\s*Diary Number\s+(\d+)\s*/\s*(\d+)\s*-\s*([\dA-Za-z-]+)\s*\(Uploaded On\s+([\d: -]+)\)", re.I)
CASE = re.compile(
    r"\s+(?=(?:(?:Crl\.A\.|C\.A\.|W\.P\.\([^)]+\)|SPL\.REF\.|SLP\s*\([^)]+\)|"
    r"SM[WC]\([^)]+\)|CURATIVE PET\(C\)|ARBIT\. PETITION|[TR]\.P\.\([^)]+\))\s+No\.\s+\d"
    r"|MA\s+\d+/))", re.I)
MAX_PDF = 250 * 1024 * 1024
PDF_WHITESPACE = b"\x00\t\n\f\r "
PDF_HEADER = re.compile(rb"^[\x00\t\n\f\r ]{0,1023}%PDF-[0-9]\.[0-9](?=[\x00\t\n\f\r ])")


def clean(value):
    return " ".join(value.split())


def entry_key(row):
    return row["date"], re.sub(r"[^a-z0-9]+", "", row["title"].lower() + row["case_number"].lower())


def sci_url(value):
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    return parsed.scheme == "https" and any(
        host == d or host.endswith("." + d)
        for d in ("sci.gov.in", "ecourts.gov.in", "s3waas.gov.in", "sci.nic.in")
    )


def read_url(url, limit, *, referer=None):
    if not sci_url(url):
        raise ValueError("Unrecognized document host: " + url)
    headers = {"User-Agent": "NyayLean/1.0"}
    if referer is not None:
        if not sci_url(referer) or urlsplit(referer).netloc != urlsplit(url).netloc:
            raise ValueError("Document referrer must be on the same official host")
        headers["Referer"] = referer
    req = Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urlopen(req, timeout=45) as response:
                if not sci_url(response.url):
                    raise ValueError("Redirect outside official hosts")
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("Response exceeds size limit")
                return response.url, data
        except HTTPError as error:
            if error.code not in {408, 429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (TimeoutError, URLError, IncompleteRead, ConnectionError) as error:
            if attempt == 2:
                raise OSError(f"Unable to read {url}: {error}") from error
        time.sleep(2 ** attempt)


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.links, self.years, self.embeds = [], [], set(), []
        self.row = self.cell = self.link = None
        self.option = None
        self.text = []
        self.headings = []
        self.heading = None
        self.hidden_content = 0
        self.table_depth = 0
        self.row_depth = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden_content += 1
        elif self.hidden_content:
            return
        elif tag == "h1":
            self.heading = []
        elif tag == "table":
            self.table_depth += 1
        elif tag == "tr" and self.row is None:
            self.row = []
            self.row_depth = self.table_depth
        elif tag == "td" and self.row is not None and self.table_depth == self.row_depth:
            self.cell = {"parts": [], "links": []}
        elif tag == "br" and self.cell is not None:
            self.cell["parts"].append("\n")
        elif tag == "a":
            self.link = {"href": attrs.get("href", ""), "parts": [], "rel": attrs.get("rel", "")}
        elif tag == "option":
            self.option = [attrs.get("value", ""), ""]
        elif tag in {"iframe", "embed", "object"}:
            self.embeds.append(attrs.get("src") or attrs.get("data") or "")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden_content = max(0, self.hidden_content - 1)
        elif self.hidden_content:
            return
        elif tag == "h1" and self.heading is not None:
            self.headings.append(clean("".join(self.heading)))
            self.heading = None
        elif tag == "a" and self.link is not None:
            self.link["label"] = clean(" ".join(self.link.pop("parts")))
            self.links.append(self.link)
            if self.cell is not None:
                self.cell["links"].append(self.link)
            self.link = None
        elif tag == "td" and self.cell is not None and self.table_depth == self.row_depth:
            self.row.append(self.cell)
            self.cell = None
        elif tag == "tr" and self.table_depth == self.row_depth:
            if self.row:
                self.rows.append(self.row)
            self.row = self.cell = None
            self.row_depth = None
        elif tag == "table":
            self.table_depth -= 1
        elif tag == "option" and self.option is not None:
            for value in self.option:
                if re.fullmatch(r"(?:19|20)\d\d", value.strip()):
                    self.years.add(int(value.strip()))
            self.option = None

    def handle_data(self, data):
        if self.hidden_content:
            return
        self.text.append(data.strip())
        if self.heading is not None:
            self.heading.append(data)
        if self.cell is not None:
            self.cell["parts"].append(data)
        if self.link is not None:
            self.link["parts"].append(data)
        if self.option is not None:
            self.option[1] += data


def parse_page(data):
    parser = Listing()
    parser.feed(data.decode("utf-8-sig"))
    parser.close()
    return parser


def record(kind, title, day, case_number, url, source_url):
    diary = parse_qs(urlsplit(url).query).get("diary_no", [None])[0]
    key = diary if diary and diary.isdigit() else hashlib.sha256(
        (title + "|" + case_number + "|" + url).encode()
    ).hexdigest()[:16]
    return {"id": f"sci-{kind}-{key}-{day}", "kind": kind, "title": title,
            "date": day, "case_number": case_number, "url": url, "source_url": source_url}


def latest(parser, source=HOME):
    news = {"judgment": [], "order": []}
    for anchor in parser.links:
        href = urljoin(source, anchor["href"])
        match = UPLOAD.search(anchor["label"])
        if match is None:
            if "/view-pdf/" in href and "Diary Number" in anchor["label"]:
                raise ValueError("Unrecognized listing format: " + anchor["label"])
            continue
        title, case_number, diary, year, date, uploaded = match.groups()
        params = parse_qs(urlsplit(href).query)
        kind = {"j": "judgment", "o": "order"}[params["type"][0]]
        day = datetime.strptime(date, "%d-%b-%Y").date().isoformat()
        if not sci_url(href) or params["diary_no"] != [diary + year] or params["order_date"] != [day]:
            raise ValueError("Viewer disagrees with listing: " + href)
        row = record(kind, title, day, case_number, href, source)
        row["uploaded_on"] = uploaded.strip()
        news[kind].append(row)
    return news


def latest_sources(fetch=read_url):
    """Refresh each panel independently, including SCI's explicit no-document result."""
    feeds = {"judgment": HOME + "latest-judgements/", "order": HOME + "latest-orders/"}
    try:
        home_url, body = fetch(HOME, 16_000_000)
    except OSError as error:
        print(f"SCI homepage unavailable; checking dedicated latest listings ({error})", flush=True)
        rows = {kind: [] for kind in feeds}
        home_url = HOME
    else:
        rows = latest(parse_page(body), home_url)
        print(f"SCI homepage: {len(rows['judgment'])} judgment links, {len(rows['order'])} order links", flush=True)
    provenance = {}
    for kind, fallback in feeds.items():
        source, status = home_url, "records"
        if not rows[kind]:
            source, body = fetch(fallback, 16_000_000)
            page = parse_page(body)
            rows[kind] = latest(page, source)[kind]
            if not rows[kind]:
                heading = r"Latest\s+Judg(?:e)?ments?" if kind == "judgment" else r"Latest\s+Orders?"
                on_listing = any(re.fullmatch(heading, title, re.I) for title in page.headings)
                explicit_empty = any(re.fullmatch(r"No\s+(?:documents?|records?)\s+found[.!]?", fragment, re.I)
                                     for fragment in page.text)
                if not on_listing or not explicit_empty:
                    raise ValueError(f"Unrecognized {kind} listing at {source}: {page.headings!r}, {len(page.links)} links")
                status = "court_reported_no_documents"
        documents = {}
        for row in rows[kind]:
            old = documents.setdefault(row["id"], row)
            if old["url"] != row["url"]:
                raise ValueError("Distinct official URLs for " + row["id"])
            if old is not row and old["uploaded_on"] != row["uploaded_on"]:
                old.setdefault("additional_upload_times", []).append(row["uploaded_on"])
        provenance[kind] = dict(source_url=source, status=status, listing_rows=len(rows[kind]),
                                document_links=len(documents))
        print(f"SCI {kind}: {source} — {status}, {len(documents)} distinct document links", flush=True)
        rows[kind] = list(documents.values())
    return rows, provenance


def landmark_rows(parser, page, year):
    result = []
    for cells in parser.rows:
        if not cells or not clean("".join(cells[0]["parts"])).isdigit():
            continue
        if len(cells) < 4:
            raise ValueError("Landmark row has fewer than four columns")
        date = datetime.strptime(clean("".join(cells[1]["parts"])), "%d-%m-%Y").date()
        if date.year != year:
            raise ValueError(f"Expected {year}, got {date}")
        title_lines = [clean(part) for part in "".join(cells[2]["parts"]).splitlines() if clean(part)]
        if not title_lines:
            raise ValueError("Missing cause title")
        if len(title_lines) == 1:
            title_lines = CASE.split(title_lines[0], maxsplit=1)
        anchor = next((a for cell in cells for a in cell["links"]
                       if re.search(r'view\s+judg[e]?ment', a["label"], re.I)), None)
        href = urljoin(page, anchor["href"]) if anchor and anchor["href"] else page
        if not sci_url(href):
            raise ValueError("Unexpected judgment link: " + href)
        row = record("landmark", title_lines[0], date.isoformat(), " ".join(title_lines[1:]), href, page)
        row["serial"] = int(clean("".join(cells[0]["parts"])))
        if len(cells) >= 5:
            summary = clean(" ".join(cells[4]["parts"]))
            citation = re.search(rf"\b{year}[:\s]+INSC[:\s]+(\d+)\b", summary[:650], re.I)
            if citation:
                row["neutral_citation"] = f"{year} INSC {citation[1]}"
        if href == page:
            row["document_url_status"] = "index_only"
        result.append(row)
    if not result and not re.search(r"no records? found", " ".join(parser.text), re.I):
        raise ValueError("No recognizable landmark rows or official empty result")
    return result


def index(out):
    if out.exists():
        raise ValueError("Choose a new snapshot directory")
    initial = parse_page(read_url(LANDMARKS, 32_000_000)[1])
    if not initial.years:
        raise ValueError("Cannot determine the SCI year selector")
    rows, feed_sources = latest_sources()
    prior = {entry_key(r): r["id"] for r in (
        json.loads(line) for line in (DATA / "landmarks.jsonl").read_text().splitlines())}
    pdf_map = DATA / "pdf_sources.json"
    originals = json.loads(pdf_map.read_text()) if pdf_map.exists() else {}
    rows["landmark"] = []
    counts = {}
    for year in sorted(initial.years, reverse=True):
        first = LANDMARKS + "?judgment_year=" + str(year)
        queue, seen = [first], set()
        count = 0
        while queue:
            page = queue.pop(0)
            if page in seen:
                continue
            seen.add(page)
            parser = parse_page(read_url(page, 64_000_000)[1])
            chunk = landmark_rows(parser, page, year)
            for row in chunk:
                row["id"] = prior.get(entry_key(row), row["id"])
                if row["id"] in originals:
                    row["direct_pdf_url"] = originals[row["id"]]
            count += len(chunk)
            rows["landmark"].extend(chunk)
            for anchor in parser.links:
                href = urljoin(page, anchor["href"])
                p = urlsplit(href)
                q = parse_qs(p.query)
                if (p.hostname == "www.sci.gov.in" and "landmark-judgment-summaries" in p.path
                    and ("next" in anchor["rel"].split() or anchor["label"].lower() in {"next", "next page", "›", "»"}
                         or re.search(r"/page/\d+", p.path) or {"paged", "page"} & q.keys())
                    and href not in seen and href not in queue and q.get("judgment_year", [str(year)]) == [str(year)]):
                    queue.append(href)
            time.sleep(0.25)
        counts[year] = count
    for kind, entries in rows.items():
        ids = Counter(row["id"] for row in entries)
        if any(n > 1 for n in ids.values()):
            raise ValueError("Duplicate record within " + kind)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "sci"
        stage.mkdir()
        for kind, entries in rows.items():
            (stage / (NAMES[kind] + ".jsonl")).write_text("".join(
                json.dumps(row, ensure_ascii=False) + "\n" for row in entries), encoding="utf-8")
        coverage = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "landmark_year_counts": counts,
                    "counts": {kind: len(entries) for kind, entries in rows.items()},
                    "latest_scope": "Official latest listings at retrieval; see the per-feed URL and source status.",
                    "latest_sources": feed_sources}
        (stage / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
        stage.rename(out)


def pdf_bytes(blob):
    # SCI's embedded endpoint can prepend blank lines. Validate the original
    # response in place so its SHA-256 and file size remain reproducible.
    return PDF_HEADER.match(blob) is not None and blob[-4096:].rstrip(PDF_WHITESPACE).endswith(b"%%EOF")


def embedded_pdf_url(viewer):
    parts = urlsplit(viewer)
    if parts.path == "/view-pdf/" and parts.hostname in {"sci.gov.in", "www.sci.gov.in"}:
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        params = dict(pairs)
        field_order = ("diary_no", "type", "order_date", "from")
        # SCI's own viewer emits this order. The live provider can return an
        # HTML error for the exact same values serialized in another order.
        if (len(pairs) == len(field_order) and set(params) == set(field_order)
                and params["from"] == "latest_judgements_order"):
            parts = parts._replace(query=urlencode([(key, params[key]) for key in field_order]))
        return parts._replace(path="/sci-get-pdf/").geturl()
    return None


def matching_embedded_document(url, viewer):
    """A signed judgment and a record of proceedings may share the diary and date."""
    endpoint = embedded_pdf_url(viewer)
    target = urlsplit(url)
    if not endpoint or target.path != "/sci-get-pdf/":
        return True
    expected = urlsplit(endpoint)
    return (target.scheme, target.netloc, parse_qs(target.query, keep_blank_values=True)) == (
        expected.scheme, expected.netloc, parse_qs(expected.query, keep_blank_values=True))


def static_pdf(url, viewer):
    endpoint = embedded_pdf_url(viewer)
    attempted = set()
    failures = []
    if not matching_embedded_document(url, viewer):
        raise ValueError("Embedded endpoint identifies a different court document")
    if url == viewer and endpoint:
        attempted.add(endpoint)
        try:
            official_viewer = endpoint.replace("/sci-get-pdf/", "/view-pdf/", 1)
            resolved, data = read_url(endpoint, MAX_PDF, referer=official_viewer)
            if pdf_bytes(data) and matching_embedded_document(resolved, viewer):
                return resolved, data
            failures.append("Embedded endpoint returned a non-PDF response")
        except (OSError, ValueError) as error:
            failures.append(f"Embedded endpoint: {error}")
    if endpoint and urlsplit(url).path == "/sci-get-pdf/":
        # Preserve the query order used by SCI's published embedded document.
        referer = urlsplit(url)._replace(path="/view-pdf/").geturl()
        resolved, data = read_url(url, MAX_PDF, referer=referer)
    else:
        resolved, data = read_url(url, MAX_PDF)
    if pdf_bytes(data) and matching_embedded_document(resolved, viewer):
        return resolved, data
    if url != viewer:
        raise ValueError("Expected PDF at original-document URL")
    page = parse_page(data)
    links = page.embeds + [a["href"] for a in page.links if re.search(
        r"(view|download|open)\s+(the\s+)?(judg[e]?ment|pdf|order)", a["label"], re.I)]
    for value in links:
        target = urljoin(resolved, value)
        if (not value or not sci_url(target) or target == resolved or target in attempted
                or not matching_embedded_document(target, viewer)):
            continue
        attempted.add(target)
        try:
            final, body = read_url(target, MAX_PDF)
            if pdf_bytes(body) and matching_embedded_document(final, viewer):
                return final, body
        except (OSError, ValueError) as error:
            failures.append(f"Linked document: {error}")
    failures.append("Viewer returned HTML without a downloadable judgment")
    raise ValueError(". ".join(failures))


def browser_pdf(viewer, browser):
    page = browser.new_page()
    hits = {}
    def observe(response):
        if not sci_url(response.url) or not matching_embedded_document(response.url, viewer):
            return
        if ".pdf" in response.url.lower() or "application/pdf" in response.headers.get("content-type", ""):
            try:
                size = int(response.headers.get("content-length", "0"))
                if size > MAX_PDF:
                    return
                data = response.body()
                if len(data) <= MAX_PDF and pdf_bytes(data):
                    hits[hashlib.sha256(data).hexdigest()] = (response.url, data)
            except Exception:
                pass
    page.on("response", observe)
    try:
        page.goto(viewer, wait_until="domcontentloaded", timeout=45000)
        for _ in range(30):
            page.wait_for_timeout(500)
            if hits:
                break
        if len(hits) != 1:
            raise ValueError(f"Viewer produced {len(hits)} identifiable PDFs")
        return next(iter(hits.values()))
    finally:
        page.close()


def document_pdf(row, overrides, year_indexes, browser):
    viewer = row["url"]
    direct = overrides.get(row["id"]) or row.get("direct_pdf_url")
    index_only = row.get("document_url_status") == "index_only"
    # Records for embedded documents already name the same URL the viewer
    # will request with its case-specific Referer.
    if direct and direct not in (viewer, embedded_pdf_url(viewer), viewer.replace("/view-pdf/", "/sci-get-pdf/", 1)):
        try:
            final, data = static_pdf(direct, viewer)
            return viewer, final, data
        except (OSError, ValueError):
            pass  # The official viewer can still provide the same original.
    if index_only:
        index_url = row["source_url"]
        if index_url not in year_indexes:
            year = int(row["date"][:4])
            page = parse_page(read_url(index_url, 64_000_000)[1])
            year_indexes[index_url] = {entry_key(r): r for r in landmark_rows(page, index_url, year)}
        located = year_indexes[index_url].get(entry_key(row))
        if located is None or located.get("document_url_status") == "index_only":
            raise ValueError("Original judgment link unresolved in dated SCI year listing")
        viewer = located["url"]
    try:
        final, data = static_pdf(viewer, viewer)
    except (OSError, ValueError):
        if browser is None:
            raise
        final, data = browser_pdf(viewer, browser)
    return viewer, final, data


def cached_receipt(row, receipt, out):
    if (not receipt or receipt.get("status") != "downloaded" or
            receipt.get("viewer_url") != row["url"] or not sci_url(receipt.get("url", ""))):
        return None
    digest = receipt.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest) or receipt.get("file") != digest + ".pdf":
        return None
    path = out / receipt["file"]
    try:
        if path.stat().st_size != receipt.get("bytes") or path.stat().st_size > MAX_PDF:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if (pdf_bytes(data) and hashlib.sha256(data).hexdigest() == digest
            and receipt.get("pdf_header_offset") == data.find(b"%PDF-", 0, 1030)):
        return {**receipt, "reused_verified_bytes": True}
    return None


def download(source, out, overrides, browser=None, collection="landmark", resume=False):
    out.mkdir(parents=True, exist_ok=True)
    kinds = list(NAMES) if collection == "all" else [collection]
    rows = [json.loads(line) for kind in kinds
            for line in (source / (NAMES[kind] + ".jsonl")).read_text().splitlines()]
    failures = 0
    year_indexes = {}
    old = {}
    previous = out / "downloads.jsonl"
    if resume and previous.exists():
        for line in previous.read_text().splitlines():
            receipt = json.loads(line)
            if receipt["id"] in old:
                raise ValueError("Duplicate previous receipt ID")
            old[receipt["id"]] = receipt
    def retrieve(row):
        cached = cached_receipt(row, old.get(row["id"]), out)
        if cached:
            return cached
        outcome = {"id": row["id"], "viewer_url": row["url"]}
        try:
            viewer, url, data = document_pdf(row, overrides, year_indexes, browser)
            outcome["viewer_url"] = viewer
            digest = hashlib.sha256(data).hexdigest()
            path = out / (digest + ".pdf")
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                with tempfile.NamedTemporaryFile("wb", dir=out, delete=False) as doc:
                    doc.write(data)
                os.replace(doc.name, path)
            outcome.update(status="downloaded", url=url, bytes=len(data), sha256=digest, file=path.name,
                           pdf_header_offset=data.find(b"%PDF-", 0, 1030))
        except Exception as exc:
            outcome.update(status="unresolved", reason=str(exc))
            print(f"{row['id']}: {exc}", file=sys.stderr, flush=True)
        time.sleep(0.25)
        return outcome

    # Browser sessions and unresolved year indexes require sequential access.
    parallel = (browser is None and len(rows) > 1 and
                all(row.get("document_url_status") != "index_only" for row in rows))
    with ExitStack() as stack:
        log = stack.enter_context(tempfile.NamedTemporaryFile(
            "w", prefix="downloads-", suffix=".partial.jsonl", dir=out, delete=False, encoding="utf-8"))
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=3)) if parallel else None
        receipts = pool.map(retrieve, rows) if pool else map(retrieve, rows)
        for outcome in receipts:
            failures += int(outcome["status"] == "unresolved")
            log.write(json.dumps(outcome, ensure_ascii=False) + "\n")
            log.flush()
    os.replace(log.name, out / "downloads.jsonl")
    return failures


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    ref = sub.add_parser("index")
    ref.add_argument("--out", required=True, type=Path)
    docs = sub.add_parser("download")
    docs.add_argument("--source", type=Path, default=DATA)
    docs.add_argument("--out", required=True, type=Path)
    docs.add_argument("--collection", choices=[*NAMES, "all"], default="landmark")
    docs.add_argument("--overrides", type=Path, help="use this explicit document resolver map")
    docs.add_argument("--browser", action="store_true")
    docs.add_argument("--resume", action="store_true", help="rehash saved PDFs and retry unresolved or invalid entries")
    opts = cli.parse_args()
    if opts.action == "index":
        index(opts.out)
        return 0
    if opts.overrides:
        overrides = json.loads(opts.overrides.read_text())
    else:
        overrides = json.loads((DATA / "pdf_sources.json").read_text())
        for path in sorted(DATA.glob("*_api_fallbacks.json")):
            overrides.update(json.loads(path.read_text()))
    if opts.browser:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                failed = download(opts.source, opts.out, overrides, browser, opts.collection, opts.resume)
            finally:
                browser.close()
    else:
        failed = download(opts.source, opts.out, overrides, collection=opts.collection, resume=opts.resume)
    print(f"{failed} unresolved document(s); results in {opts.out / 'downloads.jsonl'}")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
