import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("lake"), "Lean toolchain required for the review export")
class JudgmentAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(
            ["lake", "env", "lean", "--run", "scripts/export_judgment_arguments.lean"],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        cls.reports = json.loads(result.stdout)
        register = json.loads((ROOT / "data/interpretation/reviews.json").read_text())
        cls.findings = {finding["id"]: finding for finding in register["findings"]}

    def test_all_findings_exported_with_evidence_for_each_status(self):
        self.assertEqual(self.reports.keys(), self.findings.keys())
        for key, report in self.reports.items():
            finding = self.findings[key]
            scenarios = {scenario["id"]: scenario for scenario in finding["scenarios"]}
            with self.subTest(finding=key):
                if report["status"] == "supportedInScope":
                    self.assertTrue(report["supporting"])
                    self.assertFalse(report["witnesses"])
                if report["status"] == "counterexample":
                    self.assertTrue(report["witnesses"])
                if report["status"] == "insufficientPremises":
                    self.assertTrue(report["missing"])
                for label, state in (("supporting", "established"), ("witnesses", "denied")):
                    for sid in report[label]:
                        self.assertTrue(set(finding["requires"]) <= set(scenarios[sid]["established"]))
                        self.assertIn(finding["conclusion"], scenarios[sid][state])
                for gap in report["missing"]:
                    scenario = scenarios[gap["scenario"]]
                    fact = gap["premise"]
                    self.assertNotIn(fact, scenario["established"] + scenario["denied"])
                    self.assertEqual(gap["state"], "disputed" if fact in scenario["disputed"] else "unknown")

    def test_worked_judgments_distinguish_claims_from_judicial_assessments(self):
        self.assertEqual(self.reports["harsora-male-joinder"]["witnesses"], ["female-relative-alone"])
        self.assertEqual(self.reports["harsora-remedy"]["status"], "outsideProofBoundary")
        self.assertEqual(self.reports["peerless-no-prize"]["status"], "supportedInScope")
        self.assertEqual(self.reports["peerless-refund-alone"]["witnesses"], ["refund-without-prize"])
        self.assertEqual(self.reports["vatika-earlier-construction"]["witnesses"], ["prior-search"])
        vatika = self.reports["vatika-later-explanation"]
        self.assertEqual(vatika["status"], "insufficientPremises")
        self.assertIn("retroactiveEffect", [gap["premise"] for gap in vatika["missing"]])
