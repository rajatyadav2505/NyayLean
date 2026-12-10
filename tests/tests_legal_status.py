import csv
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from legal_status import outdated_entries


class LegalStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flags = outdated_entries()
        cls.by_id = {row["id"]: row for row in cls.flags}

    def test_directory_coverage_preserves_printed_serial_gap_and_filters_unassessed(self):
        with (ROOT / "data/statute_examples_repeals.tsv").open(encoding="utf-8", newline="") as stream:
            expected = {"repeal-" + row["serial"] for row in csv.DictReader(stream, delimiter="\t")}
        with (ROOT / "data/legislative_directory/chronological.tsv").open(encoding="utf-8", newline="") as stream:
            expected.update("directory-" + row["serial"] for row in csv.DictReader(stream, delimiter="\t")
                            if row["directory_annotation"] != "unassessed")
        self.assertEqual(set(self.by_id), expected | {"bankers-books-evidence-1891"})
        self.assertEqual(len(self.by_id), len(self.flags))
        self.assertNotIn("repeal-1712", self.by_id)
        for flag in self.flags:
            self.assertEqual(flag["category"], "outdated")
            self.assertTrue(all(flag[k] for k in ("title", "kind", "provision", "summary", "limits", "sources")))
            self.assertTrue(all(s["title"] and urlsplit(s["url"]).scheme == "https" for s in flag["sources"]))

    def test_conflicting_citations_follow_enacted_text(self):
        for serial in (672, 733, 834):
            row = self.by_id[f"repeal-{serial}"]
            self.assertIn("Act 37 of 2023", row["provision"])
            self.assertIn("First Schedule", row["provision"])
            self.assertIn("Act 23 of 2023", row["summary"])
            self.assertIn("A202337.pdf", row["sources"][0]["url"])

    def test_repeal_schedule_and_savings_distinguish_amendments(self):
        scheduled = [r for r in self.flags if r["kind"] == "Repealed by statute" and "Schedule" in r["provision"]]
        self.assertEqual(len(scheduled), 147)
        self.assertIn("Second Schedule", self.by_id["repeal-1568"]["provision"])
        amendment = self.by_id["repeal-1688"]
        self.assertIn("(Amendment)", amendment["title"])
        self.assertIn("section 6A", amendment["limits"])
        self.assertIn("different intention", amendment["limits"])

    def test_replacement_sections_distinguish_timing_and_proceedings(self):
        self.assertIn("1 July 2024", self.by_id["repeal-13"]["summary"])
        self.assertIn("after repeal", self.by_id["repeal-13"]["limits"])
        self.assertIn("pending immediately before", self.by_id["repeal-659"]["limits"])
        self.assertIn("1 October 2026", self.by_id["bankers-books-evidence-1891"]["summary"])

    def test_partial_status_stays_with_its_provision_or_goods(self):
        ndps = self.by_id["directory-519"]
        self.assertEqual(ndps["kind"], "Provision partly invalid")
        self.assertIn("32A", ndps["provision"])
        self.assertIn("section 37", ndps["limits"])
        excise = self.by_id["repeal-119"]
        self.assertEqual(excise["kind"], "Partial repeal")
        self.assertIn("entry 84", excise["summary"])

    def test_chronological_annotations_retain_scope_and_specific_dates(self):
        self.assertEqual(self.by_id["directory-4"]["kind"], "Marked spent")
        self.assertIn("no individual end date", self.by_id["directory-4"]["limits"])
        self.assertIn("12 July 2005", self.by_id["directory-502"]["summary"])
        self.assertIn("15 January 1997", self.by_id["directory-296"]["summary"])
        self.assertIn("25 September 2014", self.by_id["directory-670"]["summary"])
