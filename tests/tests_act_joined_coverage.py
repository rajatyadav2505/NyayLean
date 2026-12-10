import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_joined_coverage import report


class JoinedCoverage(unittest.TestCase):
    def test_other_official_edition_adds_act_but_does_not_fill_the_dspace_listing(self):
        sha = "a" * 64
        inventory = {"a": {"title": "A", "act_number": "3", "act_year": "1900",
                           "enactment_date_as_catalogued": "1900-02-02"}}
        publisher = {"run_id": 1, "inventory_sha256": sha, "coverage": {"acts_with_verified_original": 0},
                     "run_url": "run1"}
        source = {"a": {"listed": [{"bitstream": "x", "status": "no_mirror_candidate"}]}}
        summary = {"run_id": 2, "inventory_sha256": sha, "editions_sha256": "b" * 64,
                   "requested": 1, "verified_acts": 1, "unresolved_items": [], "distinct_verified_pdf_objects": 1}
        proof = {"page": 9, "printed_title": "A", "number": "III", "date": "2 February 1900",
                 "provision_markers": ["opening"], "method": "Poppler"}
        edition = {"item": "a", "title": "A", "printed_title": "A", "pdf_sha256": "1" * 64,
                   "pdf_bytes": 100, "pdf_pages": 12, "act_page_range": [3, 12],
                   "method": "official_alternative_edition", "dspace_original_verified": False,
                   "source_url": "https://law.gov.in/a.pdf", "act_number": "3", "enactment_year": "1900",
                   "assent_date": "1900-02-02", "page_evidence": [proof]}
        def joined():
            return report(inventory, sha, [], source, publisher, {"a": {"runs": {}}},
                          alternates=[(summary, [edition])])
        result, rows = joined()
        self.assertEqual(result["coverage"]["unique_acts_with_verified_pdf"], 1)
        self.assertEqual(rows["a"][3:8], [1, 0, 0, "none", "false"])
        proof["page"] = 13
        with self.assertRaisesRegex(ValueError, "heading"):
            joined()
        proof["page"] = 9
        summary["unresolved_items"].append("a")
        with self.assertRaisesRegex(ValueError, "unresolved"):
            joined()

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
