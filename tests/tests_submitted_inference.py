"""Exercise submitted argument intake through the same public entry as topic evaluations."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from agent_protocol import AgentError, handle

EXAMPLE = ROOT / "examples/agents/check-inference.request.json"


def example():
    return json.loads(EXAMPLE.read_text())


class SubmittedInferenceTests(unittest.TestCase):
    def test_unknown_fact_exposes_counterexample(self):
        request = example()
        result = handle(request, "snapshot")
        self.assertEqual(result["status"], "counterexample")
        self.assertEqual(result["counterexample"], {"governingLaw": False, "indianCourt": True, "boundOnPoint": False})
        self.assertEqual(result["engine"]["valuations"], 8)
        for field in ("legalPremises", "atoms", "conclusion", "facts"):
            self.assertEqual(result[field], request[field])
        for field in ("legalAcceptance", "priorUse"):
            self.assertEqual(result[field], "unresolved")
        self.assertEqual(result["legalSourceStatus"], "caller_cited_unverified")

    def test_new_evidence_and_conflicting_legal_premises(self):
        request = example()
        request["facts"]["governingLaw"] = {"value": True, "evidence": ["Fictional authority comparison F-2"]}
        self.assertEqual(handle(request, "snapshot")["status"], "valid")
        request["legalPremises"].append({"source": "Hypothetical second instrument", "pinpoint": "section 2",
                                         "expression": {"not": {"atom": "boundOnPoint"}}})
        result = handle(request, "snapshot")
        self.assertEqual(result["status"], "inconsistentPremises")
        self.assertIsNone(result["counterexample"])

    def test_negative_evidence_restricts_conclusion_and_invalid_requests_fail(self):
        request = example()
        request["facts"]["boundOnPoint"] = {"value": False, "evidence": ["Fictional adjudication F-3"]}
        self.assertEqual(handle(request, "snapshot")["status"], "counterexample")
        invalid = [
            ("facts", {"indianCourt": {"value": False}}),
            ("facts", {"indianCourt": {"value": True, "evidence": ["f"] * 2}}),
            ("facts", {"unknown": {"value": None}}),
            ("atoms", {"un declared": "description"}),
            ("legalPremises", []),
            ("legalPremises", [{"expression": {"atom": "indianCourt"}, "source": "x", "pinpoint": " " }]),
            ("conclusion", {"and": [{"atom": "indianCourt"}]}),
            ("conclusion", {"atom": "undeclared"}),
        ]
        deep = {"atom": "boundOnPoint"}
        for _ in range(24):
            deep = {"not": deep}
        invalid.append(("conclusion", deep))
        wide = {"atom": "indianCourt"}
        for _ in range(7):
            wide = {"or": [wide, wide]}
        invalid.append(("conclusion", wide))
        for key, bad in invalid:
            with self.subTest(key=key, bad=str(bad)[:65]):
                changed = deepcopy(request)
                changed[key] = bad
                with self.assertRaises(AgentError) as raised:
                    handle(changed, "snapshot")
                self.assertEqual(raised.exception.code, "invalid_request")

    def test_cli_json_and_errors(self):
        cli = [sys.executable, str(ROOT / "scripts/agent_protocol.py"), "--engine", "snapshot"]
        run = subprocess.run(cli + [str(EXAMPLE)], text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(run.stdout)["status"], "counterexample")
        bad = example()
        bad["extra"] = "ignored?"
        run = subprocess.run(cli, input=json.dumps(bad), text=True, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["error"]["code"], "invalid_request")


if __name__ == "__main__":
    unittest.main()
