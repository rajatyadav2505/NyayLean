import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_run_receipt import manifest


class RunReceipt(unittest.TestCase):
    def setUp(self):
        self.inventory = b'{"id":"a"}\n{"id":"b"}\n'
        sha = hashlib.sha256(self.inventory).hexdigest()
        summary = {"inventory_sha256": sha, "attempted_records": 1, "downloaded_records": 0,
                   "cached_records": 0, "partially_downloaded_records": 1, "pdf_failures": 0,
                   "text_failures": 0, "unique_pdfs_in_cache": 1, "texts_in_cache": 1,
                   "text_bytes_in_cache": 10, "pdf_bytes_in_cache": 100, "attachment_checks": {}}
        self.job = {"id": 10, "name": "Central Acts · shard 1/12", "conclusion": "failure", "summary": summary, "zero_verified_pdf_item_ids": []}
        artifact = {"id": 20, "name": "official-central-acts-1-of-12", "digest": "sha256:" + "1" * 64,
                    "size_in_bytes": 125, "created_at": "2026-12-10T00:01:00Z", "expires_at": "2026-12-15T00:01:00Z",
                    "workflow_run": {"id": 1, "head_branch": "main", "head_sha": "a" * 40}}
        self.obs = {"run_id": 1, "jobs": [self.job], "artifacts": [artifact]}

    def test_partial_and_unknown_are_distinct(self):
        coverage = manifest(self.obs, self.inventory)["coverage"]
        self.assertEqual((coverage["acts_reported_complete"], coverage["acts_with_verified_pdf"],
                          coverage["acts_without_reported_outcome"]), (0, 1, 1))
        self.assertNotIn("review_only_pdf_objects", coverage["summed_shard_counts"])

    def test_rejects_wrong_denominator_and_unrelated_archive(self):
        with self.assertRaisesRegex(ValueError, "inventory hash"):
            manifest(self.obs, b"wrong\n")
        self.obs["artifacts"][0]["workflow_run"]["id"] = 2
        with self.assertRaisesRegex(ValueError, "artifact provenance"):
            manifest(self.obs, self.inventory)
