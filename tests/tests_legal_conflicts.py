import unittest

from scripts.legal_conflicts import conflict_entries


INVALIDATION = "Judicial invalidation to the stated extent"
OVERRULING = "Precedent overruled on a specified proposition"


def finding(identifier, classification):
    return {
        "id": identifier,
        "classification": classification,
        "explanation": f"Explanation for {identifier}",
        "authorities": [{"title": "Operative decision", "url": "https://example.org/judgment"}],
    }


class LegalConflictTests(unittest.TestCase):
    def test_three_decisions_keep_the_checked_disposition_and_its_sources(self):
        cases = [finding("privacy-overruling", OVERRULING), finding("adr-equality", INVALIDATION),
                 finding("adr-information", INVALIDATION)]
        rows = conflict_entries(cases)
        self.assertEqual([row["id"] for row in rows], [case["id"] for case in cases])
        for case, row in zip(cases, rows):
            self.assertEqual(row["category"], "conflict")
            self.assertEqual(row["kind"], case["classification"])
            self.assertEqual(row["sources"], case["authorities"])
            self.assertEqual(row["summary"], case["explanation"])
        self.assertIn("Kharak Singh", rows[0]["limits"])
        self.assertIn("section 182(1)", rows[1]["provision"])
        self.assertIn("216(b)", rows[1]["limits"])
        self.assertIn("section 29C(1)", rows[2]["provision"])
        self.assertIn("216(a)", rows[2]["limits"])

    def test_scope_sequencing_and_synthetic_examples_do_not_count_as_decided_conflicts(self):
        pairs = [
            ("bond-event-scope", "Different subject or factual scope"),
            ("bond-period", "Disjoint periods"),
            ("bond-timetable", "Timetable revised in the same matter"),
            ("hypothetical-opposition", "Opposing propositions requiring review"),
            ("contract-exception", "Express statutory exception"),
            ("speech-ground", "Express constitutional qualification"),
            ("privacy-overruling", "Insufficient evidence for this classification"),
            ("unreviewed-example", INVALIDATION),
            ("adr-equality", OVERRULING),
        ]
        self.assertEqual(conflict_entries(finding(*pair) for pair in pairs), [])
        self.assertEqual(conflict_entries([]), [])

    def test_malformed_decision_cannot_silently_enter_the_register(self):
        item = finding("adr-equality", INVALIDATION)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            conflict_entries([item, item])
        for authorities in ([], [{"title": "Judgment", "url": ""}]):
            with self.subTest(authorities=authorities), self.assertRaisesRegex(ValueError, "authority"):
                conflict_entries([{**item, "authorities": authorities}])


if __name__ == "__main__":
    unittest.main()
