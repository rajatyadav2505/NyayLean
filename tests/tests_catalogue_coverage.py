import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import catalogue


class CoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        root_patch = patch.object(catalogue, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        row = dict(id="1", title="Example", date="2020-09-01", jurisdiction="Haryana", url="https://example.org/1")
        (self.root / "rows.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")

    def count(self, name, coverage):
        entry = next(e for e in catalogue.INVENTORIES if e.name == name)
        (self.root / "coverage.json").write_text(json.dumps(coverage), encoding="utf-8")
        return catalogue.checked_count(replace(entry, path="rows.jsonl", coverage_path="coverage.json"))

    def test_partial_capture_uses_acquired_record_count(self):
        self.assertEqual(self.count("india-code-central-acts", {"central_records": 1, "source_count": 848}), 1)

    def test_state_capture_reads_both_manifest_versions(self):
        for key in ("state_ut_records", "state_ut_act_records"):
            with self.subTest(key=key):
                self.assertEqual(self.count("india-code-state-acts", {key: 1}), 1)

    def test_rejects_wrong_total_with_valid_record(self):
        with self.assertRaisesRegex(ValueError, "read 1 rows, coverage reports 2"):
            self.count("sci-latest-judgments", {"counts": {"judgment": 2}})

    def test_year_breakdown_handles_empty_year_and_rejects_wrong_year(self):
        coverage = {"counts": {"landmark": 1}, "landmark_year_counts": {"2019": 0, "2020": 1}}
        self.assertEqual(self.count("sci-landmarks", coverage), 1)
        coverage["landmark_year_counts"] = {"2019": 1}
        with self.assertRaisesRegex(ValueError, "year counts"):
            self.count("sci-landmarks", coverage)
