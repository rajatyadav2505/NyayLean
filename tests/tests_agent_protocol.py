"""End-to-end checks for the versioned JSON agent protocol."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "scripts/agent_protocol.py"
DISCOVER = {"schemaVersion": "1.0", "operation": "discover"}


def invoke(request, mode="snapshot"):
    body = request if isinstance(request, str) else json.dumps(request)
    run = subprocess.run([sys.executable, str(APP), "-", "--engine", mode], cwd=ROOT,
                         input=body, capture_output=True, text=True, timeout=130)
    if run.stderr:
        raise AssertionError(run.stderr)
    return run.returncode, json.loads(run.stdout)


def evaluate(topic, **facts):
    return {"schemaVersion": "1.0", "operation": "evaluate", "topic": topic,
            "facts": {fact: {"value": value} for fact, value in facts.items()}}


class AgentProtocol(unittest.TestCase):
    def test_discover_includes_legal_fact_vocabulary(self):
        code, response = invoke(DISCOVER)
        self.assertEqual(code, 0)
        topic = response["topics"]["maintenance"]
        self.assertIn("award", topic["facts"])
        self.assertIn("adjust", topic["rules"])

    def test_witness_inputs_sources_and_history(self):
        request = evaluate("maintenance", prior=True, later=True, award=True, dispute=True, material=True)
        request["facts"]["prior"]["evidence"] = ["fictional-order#p2"]
        code, response = invoke(request)
        self.assertEqual(code, 0)
        self.assertIn("adjust", [r["id"] for r in response["analysis"]["supportedRequests"]])
        self.assertEqual(response["analysis"]["supportedJointCount"],
                         sum(j["status"] == "supported" for j in response["jointArguments"]))
        self.assertEqual(response["facts"]["prior"]["basis"], "referenced")
        self.assertEqual(response["facts"]["later"]["basis"], "reported")
        rules = {r["id"]: r for r in response["rules"]}
        self.assertEqual(rules["adjust"]["minimumChanges"], [{"unknown": [], "contradicted": []}])
        self.assertEqual(rules["adjust"]["priorUse"]["classification"], "support_in_sample")
        self.assertTrue(rules["adjust"]["citations"])
        self.assertTrue(response["sources"]["rajnesh"]["url"].startswith("https://"))
        joint = next(r for r in response["jointArguments"] if r["grounds"] == ["adjust", "production"])
        self.assertEqual(joint["status"], "supported")
        self.assertTrue(joint["hypothesis"])
        self.assertEqual(joint["priorUse"]["classification"], "joint_history_unverified")
        self.assertIsInstance(joint["paths"][0]["tokens"][0], list)

    def test_false_and_unknown_are_distinct_in_alternatives(self):
        _, response = invoke(evaluate("maintenance", changed=False))
        supplement = next(r for r in response["rules"] if r["id"] == "supplement")
        self.assertEqual(supplement["status"], "conditional")
        self.assertEqual({p["status"] for p in supplement["paths"]}, {"contradicted", "conditional"})
        guidance = next(r for r in response["analysis"]["unresolved"] if r["id"] == "supplement")
        self.assertEqual(guidance["minimumMissing"], [["newInfo"]])
        self.assertIn({"unknown": ["newInfo"], "contradicted": []}, supplement["minimumChanges"])
        self.assertIn({"unknown": [], "contradicted": ["changed"]}, supplement["minimumChanges"])
        _, blocked = invoke(evaluate("maintenance", prior=False, later=True))
        disclose = next(r for r in blocked["rules"] if r["id"] == "disclose")
        self.assertEqual(disclose["status"], "contradicted")

    def test_context_echo_has_no_effect_on_proofs(self):
        request = evaluate("maintenance", prior=True)
        _, bare = invoke(request)
        request["caseContext"] = {"court": "Example court", "opposingPosition": "Disputed",
                                  "relevantDates": [{"event": "Example", "date": "2024-02-29"}]}
        _, with_record = invoke(request)
        self.assertEqual(bare["rules"], with_record["rules"])
        self.assertEqual(with_record["caseContext"], request["caseContext"])
        request["caseContext"]["relevantDates"][0]["date"] = "2025-02-29"
        code, failed = invoke(request)
        self.assertEqual((code, failed["error"]["code"]), (2, "invalid_request"))

    def test_duplicate_unknown_and_non_boolean_inputs_fail(self):
        for bad in [
            '{"schemaVersion":"1.0","operation":"discover","operation":"discover"}',
            evaluate("maintenance", prior=1), evaluate("maintenance", retiredOrUnknown=True),
            {**DISCOVER, "freeText": "unexpected"},
        ]:
            with self.subTest(request=bad):
                code, response = invoke(bad)
                self.assertEqual(code, 2)
                self.assertFalse(response["ok"])
                self.assertEqual(response["error"]["code"], "invalid_request")

    @unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain")
    def test_live_lean_matches_snapshot_for_every_path(self):
        request = evaluate("maintenance", prior=True, later=True, changed=False, award=False, newInfo=True)
        code, response = invoke(request, "live")
        self.assertEqual(code, 0, response)
        self.assertEqual(response["engine"]["mode"], "live-lean")
        _, expected = invoke(request)
        for key in ("rules", "jointArguments"):
            self.assertEqual(response[key], expected[key])


if __name__ == "__main__":
    unittest.main()
