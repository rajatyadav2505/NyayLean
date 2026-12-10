import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prior_use import load, search


class PriorUse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, _ = load()

    def test_attributed_reuse_includes_side_and_pinpoint(self):
        hits = search(self.data, "sentenceState", "Maharashtra remission")["submissions"]
        self.assertEqual([h["id"] for h in hits], ["bilkis-jurisdiction"])
        self.assertIn("Shobha Gupta", hits[0]["side"])
        self.assertIn("7.1", hits[0]["pinpoint"])

    def test_opponents_and_holding_have_different_roles(self):
        hits = search(self.data, "adjust")
        self.assertEqual({r["position"] for r in hits["submissions"]}, {"supports", "opposes"})
        self.assertEqual([r["id"] for r in hits["courtPassages"]], ["rajnesh-directions"])

    def test_no_submission_even_when_judgment_has_direction(self):
        self.assertFalse(search(self.data, "disclose")["submissions"])
        self.assertTrue(search(self.data, "disclose")["courtPassages"])
        self.assertEqual(search(self.data, "supplementAdjustment"), {"submissions": [], "courtPassages": []})

    def test_search_omits_terms_found_only_in_courts_disposition(self):
        self.assertFalse(search(self.data, "identity", "dismissed")["submissions"])


if __name__ == "__main__":
    unittest.main()
