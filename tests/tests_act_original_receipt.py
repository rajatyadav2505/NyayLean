import base64
import gzip
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_original_receipt import assemble, normalized_job


class NationalOriginalReceipt(unittest.TestCase):
    def test_recombines_logged_chunks_and_checks_per_pdf_and_per_act_counts(self):
        uid = "00000000-0000-4000-8000-000000000001"
        source = json.dumps({"id": uid}).encode() + b"\n"
        doc = {"bitstream": uid, "status": "publisher_original_verified", "bytes": 40, "publisher_md5": "e"*32,
               "sha256": "b"*64, "text_sha256": "a"*64, "filename": "file.pdf",
               "mirror_object": {"lfs_sha256": "b"*64}, "mirror_path": "central/hindi/1901/file.pdf"}
        ledger = (json.dumps({"item": uid, "source_error": None, "listed": [doc]}) + "\n").encode()
        summary = {"part": "1/12", "attempted_acts": 1, "inventory_sha256": hashlib.sha256(source).hexdigest(),
                   "ledger_sha256": hashlib.sha256(ledger).hexdigest(), "all_originals_verified": 1,
                   "some_originals_verified": 0, "no_original_verified": 0, "source_errors": 0}
        packed = base64.b64encode(gzip.compress(ledger)).decode()
        logs = "date NYAYLEAN_ORIGINAL_LEDGER 0 " + packed + "\ndate NYAYLEAN_ORIGINAL_SUMMARY " + json.dumps(summary)
        job = normalized_job({"id": 10, "name": "shard 1", "conclusion": "success"}, logs)
        a = {"name": "verified-originals-shard-1", "workflow_run": {"id": 1, "head_sha": "f"*40},
             "digest": "sha256:"+"1"*64, "id": 20, "expires_at":"2027-03-10T10:00:00Z"}
        result, output = assemble(1, [job], [a], source)
        self.assertEqual(json.loads(output)["item"], uid)
        self.assertEqual(result["coverage"]["distinct_verified_pdfs"], 1)
        self.assertEqual(result["coverage"]["acts_with_verified_original"], 1)
        with self.assertRaisesRegex(ValueError, "ledger SHA"):
            normalized_job(job, logs.replace(summary["ledger_sha256"], "0"*64))
