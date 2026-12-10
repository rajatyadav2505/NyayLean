import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from status_register import status_register


class IssueExportTests(unittest.TestCase):
    def test_join_keeps_separate_points_and_source_disagreement(self):
        checks = [
            dict(entryId="vaidya-injunction-discretion", point="Interpretation",
                 result="Question referred on the date of the order"),
            dict(entryId="vaidya-injunction-discretion", point="Detention", result="Interim relief in this case"),
            dict(entryId="arbitration-stamping-interplay", point="Stamping", result="Question decided on this point"),
            dict(entryId="citation-672", point="Act number", result="Discrepancy between sources"),
        ]
        entries = {row["id"]: row for row in status_register([], checks)["entries"]}
        self.assertEqual(entries["vaidya-injunction-discretion"]["evidenceChecks"], checks[:2])
        self.assertEqual(entries["arbitration-stamping-interplay"]["evidenceChecks"], checks[2:3])
        self.assertEqual(entries["citation-672"]["evidenceChecks"], checks[3:])
        self.assertNotIn("evidenceChecks", entries["directory-4"])

    def test_offline_preview_does_not_invent_classifications(self):
        self.assertFalse(any("evidenceChecks" in row for row in status_register([])["entries"]))
        with self.assertRaisesRegex(ValueError, "no issue observations"):
            status_register([], [])

    def test_orphaned_observation_fails_the_build(self):
        with self.assertRaisesRegex(ValueError, "Invalid Lean issue observation"):
            status_register([], [dict(entryId="missing", point="unknown", result="example")])


if __name__ == "__main__":
    unittest.main()
