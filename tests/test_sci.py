import tempfile
import unittest
import json
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

from scripts import sci


class SciTests(unittest.TestCase):
    def test_pinned_listing_coverage_and_document_links(self):
        coverage = json.loads((sci.DATA / "coverage.json").read_text())
        years = defaultdict(list)
        ids = set()
        for kind, filename in sci.NAMES.items():
            rows = [json.loads(s) for s in (sci.DATA / (filename + ".jsonl")).read_text().splitlines()]
            self.assertEqual(len(rows), coverage["counts"][kind])
            for row in rows:
                self.assertNotIn(row["id"], ids)
                ids.add(row["id"])
                self.assertEqual(kind, row["kind"])
                self.assertTrue(sci.sci_url(row["direct_pdf_url"]))
                if kind == "landmark":
                    self.assertRegex(row["neutral_citation"], r"^\d{4} INSC \d+$")
                    years[row["date"][:4]].append(row["serial"])
        self.assertEqual({year: len(serials) for year, serials in years.items()},
                         coverage["landmark_year_counts"])
        for serials in years.values():
            self.assertEqual(sorted(serials), list(range(1, len(serials) + 1)))

    def test_landmark_title_number_and_judgment_link(self):
        html = b"""<select><option value="2025">2025</option></select>
        <table><tr><td>1</td><td>02-01-2025</td><td>A vs B<br>W.P.(C) No. 1/2024</td>
        <td>Subject</td><td><p>Summary text</p><a href="/view-pdf/?diary_no=12024">View Judgment</a></td></tr></table>"""
        parser = sci.parse_page(html)
        self.assertEqual(parser.years, {2025})
        row, = sci.landmark_rows(parser, sci.LANDMARKS, 2025)
        self.assertEqual(row["title"], "A vs B")
        self.assertEqual(row["case_number"], "W.P.(C) No. 1/2024")
        self.assertIn("/view-pdf/", row["url"])
        with self.assertRaises(ValueError):
            sci.landmark_rows(parser, sci.LANDMARKS, 2026)

    def test_no_implicit_empty_result(self):
        with self.assertRaises(ValueError):
            sci.landmark_rows(sci.parse_page(b"<div>Loading...</div>"), sci.LANDMARKS, 2025)
        self.assertEqual(sci.landmark_rows(
            sci.parse_page(b"<div>No records found</div>"), sci.LANDMARKS, 1950), [])

    def test_latest_links_checked_against_listed_date(self):
        def anchor(kind, day):
            return (f'<a href="/view-pdf/?diary_no=12025&amp;type={kind}&amp;order_date={day}">'
                    'A VS. B - - Diary Number 1 / 2025 - 02-Jan-2025 (Uploaded On 03-01-2025 09:00:00)</a>')
        sample = anchor("j", "2025-01-02") + anchor("o", "2025-01-02")
        self.assertEqual(sci.latest(sci.parse_page(sample.encode()))["order"][0]["case_number"], "")
        with self.assertRaises(ValueError):
            sci.latest(sci.parse_page((sample + anchor("o", "2025-01-03")).encode()))

    def test_reject_html_and_truncated_bytes(self):
        self.assertFalse(sci.pdf_bytes(b"<html>%%EOF</html>"))
        self.assertFalse(sci.pdf_bytes(b"%PDF-1.6 partial"))
        self.assertTrue(sci.pdf_bytes(b"%PDF-1.6\n%%EOF\n"))

    def test_whitespace_prefixed_response_is_archived_byte_for_byte(self):
        import hashlib
        payload = b"\n" * 24 + b"%PDF-1.5\n%%EOF\r\n"
        self.assertFalse(sci.pdf_bytes(b"<!--" + payload))
        self.assertFalse(sci.pdf_bytes(b" " * 1025 + payload))
        self.assertFalse(sci.pdf_bytes(payload + b"<html>"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            url = "https://api.sci.gov.in/example.pdf"
            rows = [dict(id=i, url=url) for i in ("example", "also-listed")]
            (root / "landmarks.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
            with patch.object(sci, "read_url", return_value=(url, payload)), patch.object(sci.time, "sleep"):
                self.assertEqual(sci.download(root, root / "out", {}), 0)
            receipts = [json.loads(line) for line in (root / "out/downloads.jsonl").read_text().splitlines()]
            self.assertEqual([r["id"] for r in receipts], ["example", "also-listed"])
            for r in receipts:
                self.assertEqual(r["sha256"], hashlib.sha256(payload).hexdigest())
                self.assertEqual(r["pdf_header_offset"], 24)
                self.assertEqual((root / "out" / r["file"]).read_bytes(), payload)
            with patch.object(sci, "read_url", side_effect=AssertionError("unexpected fetch")) as read:
                self.assertEqual(sci.download(root, root / "out", {}, resume=True), 0)
                read.assert_not_called()
            (root / "out" / receipts[0]["file"]).write_bytes(b"corrupt")
            with patch.object(sci, "read_url", return_value=(url, payload)), patch.object(sci.time, "sleep"):
                self.assertEqual(sci.download(root, root / "out", {}, resume=True), 0)

    def test_empty_judgment_page_preserves_orders(self):
        order = (b'<a href="/view-pdf/?diary_no=12025&amp;type=o&amp;order_date=2025-01-02">'
                 b'A VS. B - - Diary Number 1 / 2025 - 02-Jan-2025 (Uploaded On 03-01-2025 09:00:00)</a>')
        listing = sci.HOME + "latest-judgements/"
        pages = {sci.HOME: order, listing: b"<h1>Latest Judgements</h1><p>No Documents found.</p>"}
        rows, coverage = sci.latest_sources(lambda url, limit: (url, pages[url]))
        self.assertEqual(len(rows["order"]), 1)
        self.assertEqual(rows["judgment"], [])
        self.assertEqual(coverage["judgment"]["status"], "court_reported_no_documents")
        for incomplete in (b"<h1>Latest Judgements</h1><p>Loading...</p>",
                           b"<h1>Search</h1><p>No Documents found.</p>",
                           b"<h1>Latest Judgements</h1><template><p>No Documents found.</p></template>"):
            pages[listing] = incomplete
            with self.subTest(body=incomplete), self.assertRaisesRegex(ValueError, "Unrecognized judgment listing"):
                sci.latest_sources(lambda url, limit: (url, pages[url]))

    def test_unreachable_homepage_recovers_from_fresh_dedicated_pages(self):
        order = (b'<a href="/view-pdf/?diary_no=12025&amp;type=o&amp;order_date=2025-01-02">'
                 b'A VS. B - - Diary Number 1 / 2025 - 02-Jan-2025 (Uploaded On 03-01-2025 09:00:00)</a>')
        def fetch(url, limit):
            if url == sci.HOME:
                raise OSError("timeout")
            if url.endswith("/latest-orders/"):
                return url, order
            return url, b"<h1>Latest Judgements</h1><p>No Documents found.</p>"
        rows, coverage = sci.latest_sources(fetch)
        self.assertEqual(rows["order"][0]["source_url"], sci.HOME + "latest-orders/")
        self.assertEqual(coverage["judgment"]["status"], "court_reported_no_documents")
        self.assertEqual(coverage["order"]["document_links"], 1)

    def test_embedded_original_precedes_rediscovery_of_index_only_row(self):
        direct = "https://api.sci.gov.in/supremecourt/case.pdf"
        row = dict(id="example", url=sci.LANDMARKS, document_url_status="index_only", direct_pdf_url=direct)
        pdf = b"%PDF-1.7\n%%EOF"
        with patch.object(sci, "read_url", return_value=(direct, pdf)) as read:
            self.assertEqual(sci.document_pdf(row, {}, {}, None), (sci.LANDMARKS, direct, pdf))
            read.assert_called_once_with(direct, sci.MAX_PDF)

    def test_stale_direct_link_uses_same_case_viewer(self):
        viewer = sci.HOME + "view-pdf/?diary_no=12025&type=j"
        endpoint = viewer.replace("/view-pdf/", "/sci-get-pdf/")
        stale = "https://api.sci.gov.in/unavailable.pdf"
        pdf = b"%PDF-1.7\n%%EOF"
        row = dict(id="case", url=viewer, direct_pdf_url=stale)
        with patch.object(sci, "read_url", side_effect=[OSError("404"), (endpoint, pdf)]) as read:
            self.assertEqual(sci.document_pdf(row, {}, {}, None), (viewer, endpoint, pdf))
            self.assertEqual([call.args[0] for call in read.call_args_list], [stale, endpoint])

    def test_original_viewer_query_order_is_preserved_on_download(self):
        viewer = sci.HOME + "view-pdf/?diary_no=604872026&from=latest_judgements_order&order_date=2026-12-02&type=j"
        ordered = sci.HOME + "sci-get-pdf/?diary_no=604872026&type=j&order_date=2026-12-02&from=latest_judgements_order"
        published = ordered.replace("/sci-get-pdf/", "/view-pdf/")
        row = dict(id="case", url=viewer, direct_pdf_url=viewer.replace("/view-pdf/", "/sci-get-pdf/"))
        body = b"\n" * 24 + b"%PDF-1.7\n%%EOF\n\n"
        with patch.object(sci, "read_url", return_value=(ordered, body)) as fetch:
            self.assertEqual(sci.document_pdf(row, {}, {}, None), (viewer, ordered, body))
            fetch.assert_called_once_with(ordered, sci.MAX_PDF, referer=published)

    def test_transient_http_failure_retries_and_permanent_failure_propagates(self):
        url = sci.HOME + "original.pdf"
        data = b"%PDF-1.7\n%%EOF"
        body = BytesIO(data)
        body.url = url
        temporary = HTTPError(url, 503, "busy", {}, None)
        permanent = HTTPError(url, 404, "absent", {}, None)
        with patch.object(sci.time, "sleep"), patch.object(sci, "urlopen", side_effect=[temporary, body]) as fetch:
            self.assertEqual(sci.read_url(url, 100), (url, data))
            self.assertEqual(fetch.call_count, 2)
        with patch.object(sci, "urlopen", side_effect=permanent) as fetch:
            with self.assertRaises(HTTPError):
                sci.read_url(url, 100)
            self.assertEqual(fetch.call_count, 1)

    def test_download_records_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = {"id": "case", "url": sci.HOME + "view-pdf/?diary_no=1"}
            (root / "landmarks.jsonl").write_text(json.dumps(row) + "\n")
            with patch.object(sci, "read_url", side_effect=OSError("unavailable")), patch.object(sci.time, "sleep"):
                self.assertEqual(sci.download(root, root / "out", {}), 1)
            receipt = json.loads((root / "out" / "downloads.jsonl").read_text())
            self.assertEqual(receipt["status"], "unresolved")
            self.assertEqual(list((root / "out").glob("*.pdf")), [])


if __name__ == "__main__":
    unittest.main()
