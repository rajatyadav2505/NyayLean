import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.response import addinfourl

from scripts import state_official_editions as editions


class OfficialEditions(unittest.TestCase):
    def test_registered_items_bind_to_selected_titles_and_jurisdictions(self):
        entries = editions.entries()
        self.assertIn("extension_notification_with_appendix", {e["kind"] for e in entries})
        self.assertIn("legacy_state_gazette", {e["kind"] for e in entries})

    def test_versioned_alternate_receipt_and_failed_identity(self):
        fixture = b"%PDF-1.4\nFictional source for receipt validation\n%%EOF\n"
        digest = hashlib.sha256(fixture).hexdigest()
        entry = {**editions.entries()[0], "sha256": digest}
        def fetch(url):
            return addinfourl(io.BytesIO(fixture), {"Content-Length": str(len(fixture))}, url)
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            def match(_pdf, locator):
                return {"pdfPage": locator["page"], "method": "embedded", "markers": locator["markers"]}
            with patch.object(editions, "find_evidence", side_effect=match):
                receipt = editions.verify(entry, dest, fetch)
            self.assertIs(receipt["originalBitstreamVerified"], False)
            self.assertEqual(receipt["sha256"], digest)
            self.assertEqual(json.loads(next((dest / "receipts").rglob("*.json")).read_bytes()), receipt)
            self.assertEqual((dest / "pdf" / (digest + ".pdf")).read_bytes(), fixture)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                editions.verify({**entry, "sha256": "0" * 64}, dest / "changed", fetch)
            with patch.object(editions, "find_evidence", side_effect=ValueError("wrong edition")), self.assertRaisesRegex(ValueError, "wrong edition"):
                editions.verify(entry, dest / "wrong", fetch)
            for name in ("changed", "wrong"):
                self.assertFalse(list((dest / name).rglob("*.pdf")))
                self.assertFalse(list((dest / name).rglob("*.json")))

    def test_all_identity_markers_must_appear_on_one_cited_page(self):
        locator = {"page": 24, "throughPage": 26, "markers": ["Act No. 14", "prevention of violence"]}
        pages = {24: b"Act No. 14", 25: b"prevention of violence", 26: b"Act No.14 and prevention\nof violence"}
        def extract(args, **kwargs):
            self.assertEqual(args[1], "-f")
            return type("Result", (), {"stdout": pages[int(args[2])]})()
        with patch.object(editions.subprocess, "run", side_effect=extract):
            evidence = editions.find_evidence(Path("fixture.pdf"), locator)
        self.assertEqual((evidence["pdfPage"], evidence["method"]), (26, "embedded"))
