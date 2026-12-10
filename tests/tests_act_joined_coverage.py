import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_joined_coverage import report


class JoinedCoverage(unittest.TestCase):
    def test_duplicate_act_and_duplicate_pdf_each_count_once(self):
        sha = "a"*64
        m = {"run_id": 1, "inventory_sha256": sha, "run_url": "run1",
             "central_shards": [{"shard": 1, "summary": {"pdf_failures": 0}, "zero_verified_pdf_item_ids": []},
                                {"shard": 2, "summary": {"pdf_failures": 1}, "zero_verified_pdf_item_ids": ["b"]}],
             "coverage": {"acts_with_verified_pdf": 1}}
        original = {"bitstream": "stream", "status": "publisher_original_verified", "publisher_md5": "f"*32, "sha256": "b"*64, "bytes": 100}
        publisher = {"run_id": 2, "inventory_sha256": sha, "coverage": {"acts_with_verified_original": 2},
                     "run_url": "run2"}
        rows = {"a": {"listed": [original]}, "b": {"listed": [dict(original, sha256="c"*64)]}}
        audit = {"a": {"runs": {"1": {"attachments": [original]}}}, "b": {"runs": {"1": {"attachments": []}}}}
        result, _ = report({"a": {}, "b": {}}, sha, [m], rows, publisher, audit)
        c = result["coverage"]
        self.assertEqual(c["unique_acts_with_verified_pdf"], 2)
        self.assertEqual(c["unique_pdf_hashes_across_runs"], 2)
        self.assertEqual(c["unique_pdf_bytes_across_runs"], 200)
        self.assertEqual(c["verified_attachment_receipts_by_run"], {"1": 1, "2": 2})
        self.assertEqual(c["exact_method_membership"], {"1,2": 1, "2": 1})
        audit["b"]["runs"]["1"]["attachments"].append(original)
        with self.assertRaisesRegex(ValueError, "Act ID sets differ"):
            report({"a": {}, "b": {}}, sha, [m], rows, publisher, audit)
