import tempfile
import unittest
import json
from collections import defaultdict
from pathlib import Path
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
