import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_retained_review import TARGETS, verify
from act_texts import key_for, save_json
from tests_official_renditions import pdf


@unittest.skipUnless(shutil.which("pdftotext"), "Poppler needed for offline heading checks")
class RetainedReview(unittest.TestCase):
    def test_validated_archive_cannot_supply_different_bytes_or_title(self):
        item = "3f827aa5-f5e5-40da-9771-3e9d8067e422"
        stream = TARGETS[item]
        title = "The All-India Institutes of Medical Science Act, 1956"
        act = {"id":item, "title":title, "act_number":"25", "act_year":"1956", "enactment_date_as_catalogued":"1956-06-02"}
        canonical = f"https://indiacode.gov.in/server/api/core/bitstreams/{stream}/content"
        data = pdf(["THE ALL-INDIA INSTITUTES OF MEDICAL SCIENCES ACT, 1956", "ACT NO. 25 OF 1956", "[2nd June, 1956.]"])
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "review/pdf" / (sha + ".pdf")
            file.parent.mkdir(parents=True)
            file.write_bytes(data)
            save_json(root / "failures" / (key_for(item) + ".json"), {"source":act,"error":canonical})
            old = {"verification":"identity_unverified","sha256":sha,"bytes":len(data),"url":canonical,"final_url":canonical,
                   "expected_identity":{"title":title,"act_number":"25","year":"1956"},
                   "source_metadata":{"checksum":{"checkSumAlgorithm":"MD5","value":"f"*32}, "bytes":83},
                   "observed_source_checksum":hashlib.md5(data).hexdigest(), "retrieved_at":"2026-12-10"}
            save_json(root / "review/receipts" / key_for(canonical) / (sha + ".json"), old)
            checked = verify(act, stream, root, root / "checked")
            self.assertEqual(checked["physical_pdf_page"], 1)
            self.assertIn("a1956-25.pdf", checked["independent_official_heading_page"])
            self.assertEqual(checked["observed_sha256"], sha)
            file.write_bytes(data.replace(b"SCIENCES", b"UNRELATED"))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                verify(act, stream, root, root / "tampered")
