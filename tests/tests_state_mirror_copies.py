import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.response import addinfourl
from scripts import state_mirror_copies as copies


class StateMirrorCopies(unittest.TestCase):
    def test_size_and_official_md5_select_the_exact_attachment(self):
        pdf = b"%PDF-1.7\nexample document\n%%EOF\n"
        base = {"filename": "example.pdf", "bytes": len(pdf), "original_url": "https://indiacode.gov.in/proof"}
        good = {**base, "bitstream": "matching", "publisher_md5": hashlib.md5(pdf, usedforsecurity=False).hexdigest()}
        bad = {**base, "bitstream": "unrelated", "publisher_md5": "0" * 32}
        def source(url):
            return addinfourl(BytesIO(pdf), {}, url)
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            with self.assertRaisesRegex(ValueError, "no publisher"):
                copies.match_copy("https://example.org/no", [bad], dest, source)
            self.assertFalse((dest / "pdf").exists())
            matched = copies.match_copy("https://example.org/yes", [bad, good], dest, source)
            self.assertEqual([r["bitstream"] for r in matched], ["matching"])
            self.assertEqual(matched[0]["sha256"], hashlib.sha256(pdf).hexdigest())
            self.assertEqual(next((dest / "pdf").iterdir()).read_bytes(), pdf)

    def test_only_the_nominated_ledger_can_select_originals(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            copies.uncovered(b"changed or newer ledger")
