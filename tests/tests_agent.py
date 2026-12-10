"""Exercise the public JSON contract against the repository’s registered topics and paths."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/agent.py"
REGISTER = json.loads((ROOT / "data/arguments/rules.json").read_text())
SCHEMA = json.loads((ROOT / "schemas/agent-request.schema.json").read_text())
DISCOVER = {"schemaVersion": "1.0", "operation": "discover"}


def evaluate(topic="maintenance", **assumptions):
    return {"schemaVersion": "1.0", "operation": "evaluate", "topic": topic,
            "facts": {fact: {"value": value} for fact, value in assumptions.items()}}


def invoke(payload, *options, cwd=None):
    body = payload if isinstance(payload, str) else json.dumps(payload)
    result = subprocess.run([sys.executable, str(CLI), *options], input=body, text=True,
                            capture_output=True, cwd=cwd, timeout=120)
    try:
        return result.returncode, json.loads(result.stdout)
    except ValueError:
        raise AssertionError(f"CLI returned no JSON: {result.stderr[:1000]}") from None


def rules_by_id(response):
    return {rule["id"]: rule for rule in response["rules"]}


def enum_values(node):
    """Read the vocabulary in an inline enum or a local schema definition."""
    if "$ref" in node:
        pointer = node["$ref"]
        if not pointer.startswith("#/$defs/"):
            raise AssertionError(f"Expected a local schema definition, got {pointer!r}")
        node = SCHEMA["$defs"][pointer.removeprefix("#/$defs/")]
    return set(node["enum"])


def case_record():
    return {
        "asOf": "2024-02-29", "jurisdiction": "India, Maharashtra",
        "posture": "Interim application", "relief": "Record an earlier order",
        "parties": [{"id": "P1", "role": "Applicant"}, {"id": "P2", "role": "Respondent"}],
        "sources": [{"id": "E1", "label": "Filed statement", "locator": "Exhibit 1, page 2"}],
        "assertions": [
            {"fact": "prior", "status": "evidenced", "statement": "The statement describes a prior proceeding.",
             "sourceIds": ["E1"], "partyId": "P1"},
            {"fact": "award", "status": "alleged", "statement": "An award is alleged.", "sourceIds": [],
             "partyId": "P1"},
            {"fact": "award", "status": "denied", "statement": "The other party denies an award.",
             "sourceIds": [], "partyId": "P2"},
        ],
    }


class AgentContract(unittest.TestCase):
    def successful(self, payload, *options):
        code, result = invoke(payload, *options)
        self.assertEqual(code, 0, result)
        self.assertIs(result["ok"], True)
        self.assertEqual(result["schemaVersion"], "1.0")
        return result

    def check_rejected(self, payload):
        code, result = invoke(payload, "-")
        self.assertNotEqual(code, 0, result)
        self.assertIs(result["ok"], False)
        self.assertEqual(result["schemaVersion"], "1.0")
        self.assertTrue(result["error"]["code"])
        self.assertTrue(result["error"]["message"])

    def test_discovery_and_schema_match_the_register(self):
        discovery = self.successful(DISCOVER, "-")
        self.assertEqual(discovery["operation"], "discover")
        self.assertEqual(set(discovery["topics"]), set(REGISTER["topics"]))
        form = SCHEMA["$defs"]["evaluate"]
        self.assertEqual(set(form["properties"]["topic"]["enum"]), set(REGISTER["topics"]))
        scoped = {item["if"]["properties"]["topic"]["const"]: item["then"]["properties"]
                  for item in form["allOf"]}
        self.assertEqual(set(scoped), set(REGISTER["topics"]))
        for topic, spec in REGISTER["topics"].items():
            with self.subTest(topic=topic):
                found = discovery["topics"][topic]
                self.assertEqual(found["facts"], spec["facts"])
                expected = {key for key, rule in REGISTER["rules"].items() if rule["topic"] == topic}
                self.assertEqual(set(found["rules"]), expected)
                fact_names = scoped[topic]["facts"]["propertyNames"]
                assertion_fact = scoped[topic]["case"]["properties"]["assertions"]["items"]["properties"]["fact"]
                self.assertEqual(enum_values(fact_names), set(spec["facts"]))
                self.assertEqual(enum_values(assertion_fact), set(spec["facts"]))

    def test_all_registered_rules_and_same_topic_joint_grounds(self):
        # These uniform profiles cover the three statuses for each registered, positive-premise rule.
        # Individual branches with a mixture of true, false and unknown are exercised below.
        for topic, spec in REGISTER["topics"].items():
            expected = {key for key, item in REGISTER["rules"].items() if item["topic"] == topic}
            for value, status in [(True, "supported"), (False, "contradicted"), (None, "conditional")]:
                with self.subTest(topic=topic, value=value):
                    request = evaluate(topic, **dict.fromkeys(spec["facts"], value)) if value is not None else evaluate(topic)
                    result = self.successful(request, "--engine", "snapshot", "-")
                    self.assertEqual(result["engine"]["mode"], "verified-enumeration")
                    self.assertEqual(set(result["facts"]), set(spec["facts"]))
                    self.assertEqual(set(rules_by_id(result)), expected)
                    for rule in result["rules"]:
                        self.assertEqual(rule["status"], status)
                        self.assertTrue(rule["paths"])
                        self.assertTrue(all(path["status"] == status for path in rule["paths"]))
                        entry = REGISTER["rules"][rule["id"]]
                        source = entry["source"]
                        self.assertIn(source, rule["sourceIds"])
                        self.assertEqual(REGISTER["sources"][source]["url"], result["sources"][source]["url"])
                        self.assertTrue(any(c["source"] == source and c["pinpoint"] == entry["pinpoint"]
                                            for c in rule["citations"]))
                    direct = sorted(key for key in expected if REGISTER["rules"][key]["kind"] == "Direct application")
                    expected_groups = {frozenset(group) for size in range(2, len(direct) + 1)
                                       for group in combinations(direct, size)}
                    self.assertEqual({frozenset(j["grounds"]) for j in result["jointArguments"]}, expected_groups)
                    self.assertEqual(len(result["jointArguments"]), len(expected_groups))
                    for joint in result["jointArguments"]:
                        self.assertEqual(joint["status"], status)
                        self.assertGreaterEqual(len(joint["grounds"]), 2)
                        self.assertTrue(set(joint["grounds"]) <= expected)
                        self.assertTrue(all(REGISTER["rules"][g]["kind"] == "Direct application"
                                            for g in joint["grounds"]))

    def test_alternatives_and_nested_steps_identify_specific_gaps(self):
        request = evaluate(prior=True, later=True, award=False, changed=False)
        result = self.successful(request, "--engine", "snapshot", "-")
        rules = rules_by_id(result)
        self.assertEqual(rules["disclose"]["status"], "supported")
        self.assertEqual(rules["adjust"]["status"], "contradicted")
        self.assertIn("r:disclose", rules["adjust"]["paths"][0]["tokens"])
        self.assertEqual(rules["adjust"]["paths"][0]["contradicted"], ["award"])
        self.assertEqual(rules["supplement"]["status"], "conditional")
        splits = {path["status"]: path for path in rules["supplement"]["paths"]}
        self.assertEqual(splits["contradicted"]["contradicted"], ["changed"])
        self.assertEqual(splits["conditional"]["unknown"], ["newInfo"])
        gaps = {(tuple(option["unknown"]), tuple(option["contradicted"]))
                for option in rules["supplement"]["minimumChanges"]}
        self.assertEqual(gaps, {((), ("changed",)), (("newInfo",), ())})
        self.assertEqual(rules["supplementAdjustment"]["status"], "contradicted")
        self.assertTrue(all("award" in p["contradicted"] for p in rules["supplementAdjustment"]["paths"]))

        request["facts"]["newInfo"] = {"value": True}
        later = rules_by_id(self.successful(request, "--engine", "snapshot", "-"))
        self.assertEqual(later["supplement"]["status"], "supported")
        self.assertEqual(later["supplementAdjustment"]["status"], "contradicted")

    def test_case_assertions_never_supply_truth_by_themselves(self):
        request = evaluate()
        context = {"court": "Family Court", "jurisdiction": "Maharashtra", "stage": "Interim",
                   "reliefSought": "Disclosure of the earlier order", "opposingPosition": "Prior award disputed",
                   "relevantDates": [{"event": "Application filed", "date": "2024-02-28"}]}
        request.update(caseId="fictional-01", case=case_record(), caseContext=context)
        first = self.successful(request, "--engine", "snapshot", "-")
        self.assertEqual(first["case"], request["case"])
        self.assertEqual(first["caseContext"], context)
        self.assertEqual(first["caseId"], request["caseId"])
        self.assertIsNone(first["facts"]["prior"]["value"])
        self.assertIsNone(first["facts"]["award"]["value"])
        self.assertEqual(rules_by_id(first)["disclose"]["status"], "conditional")
        request["facts"] = {"prior": {"value": True, "evidence": ["Exhibit 1, page 2"]},
                            "later": {"value": True}, "award": {"value": True}}
        assumed = self.successful(request, "--engine", "snapshot", "-")
        self.assertEqual(rules_by_id(assumed)["adjust"]["status"], "supported")
        self.assertIn("award", {note["fact"] for note in assumed["assumptionNotes"]})
        self.assertEqual(assumed["facts"]["prior"]["evidence"], ["Exhibit 1, page 2"])

    def test_explicit_unknown_and_omission_have_same_effect(self):
        absent = self.successful(evaluate(prior=True), "--engine", "snapshot", "-")
        stated = self.successful(evaluate(prior=True, later=None), "--engine", "snapshot", "-")
        self.assertEqual(absent["facts"], stated["facts"])
        self.assertEqual(absent["rules"], stated["rules"])
        self.assertEqual(absent["jointArguments"], stated["jointArguments"])

    def test_cli_rejects_malformed_and_out_of_scope_intakes(self):
        bad_inputs = [
            "", "[]", "{", "null", '{"schemaVersion":"1.0","operation":"discover","operation":"discover"}',
            '{"schemaVersion":"1.0","operation":"evaluate","topic":"maintenance","facts":{"prior":{"value":null,"value":true}}}',
            {**DISCOVER, "schemaVersion": 1}, {**DISCOVER, "case": {}}, {"operation": "discover"},
            {**evaluate(), "topic": "unregistered"}, {**evaluate(), "facts": []},
            evaluate(pending=True), evaluate(prior="yes"), evaluate(prior=1),
            {**evaluate(), "facts": {"prior": True}}, {**evaluate(), "facts": {"prior": {}}},
            {**evaluate(), "facts": {"prior": {"value": True, "evidence": "E1"}}},
            {**evaluate(), "facts": {"prior": {"value": True, "evidence": ["  "]}}},
            {**evaluate(), "caseId": " "}, {**evaluate(), "caseId": "x" * 257},
            {**evaluate(), "facts": {"prior": {"value": False, "evidence": ["E1", "E1"]}}},
            {**evaluate(), "facts": {"prior": {"value": False, "evidence": ["x" * 513]}}},
            {**evaluate(), "caseContext": {"relevantDates": [{"event": "Filing", "date": "2025-02-29"}]}},
            {**evaluate(), "unknownField": True},
        ]
        for payload in bad_inputs:
            with self.subTest(payload=payload):
                self.check_rejected(payload)

    def test_case_requires_valid_dates_labels_ids_and_references(self):
        assertion = case_record()["assertions"][0]
        invalid_cases = [
            {"asOf": "2025-02-29"}, {"asOf": "2024-2-29"}, {"jurisdiction": " "},
            {"sources": {}}, {"relief": 3}, {"unrecognized": ""},
            {"parties": [{"id": "P1", "role": "Applicant"}, {"id": "P1", "role": "Respondent"}]},
            {"sources": [{"id": "E1", "label": "Order", "locator": "p. 1"}] * 2},
            {"assertions": [{**assertion, "partyId": "absent"}]},
            {"assertions": [{**assertion, "sourceIds": ["absent"]}]},
            {"assertions": [{**assertion, "sourceIds": ["E1", "E1"]}]},
            {"assertions": [{**assertion, "sourceIds": []}]},
            {"assertions": [{**assertion, "fact": "pending"}]},
            {"assertions": [{**assertion, "status": "unregistered"}]},
        ]
        for change in invalid_cases:
            with self.subTest(change=change):
                self.check_rejected({**evaluate(), "case": {**case_record(), **change}})

    def test_file_input_and_real_mcp_subprocess(self):
        request = {**evaluate(prior=True, later=True, award=False), "case": case_record()}
        envelopes = [
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25",
              "capabilities": {}, "clientInfo": {"name": "contract-test", "version": "1"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/call", "params": {"name": "nyaylean_discover"}},
            {"id": 3, "method": "tools/call", "params": {"name": "nyaylean_query", "arguments": request}},
        ]
        with tempfile.TemporaryDirectory() as workdir:
            file = Path(workdir) / "fictional intake.json"
            file.write_text(json.dumps(request), encoding="utf-8")
            code, cli = invoke("", "--engine", "snapshot", str(file), cwd=workdir)
            self.assertEqual(code, 0, cli)
            wire = "\n".join(json.dumps({"jsonrpc": "2.0", **frame}) for frame in envelopes) + "\n"
            process = subprocess.run([sys.executable, str(ROOT / "scripts/mcp_server.py"),
                                      "--engine", "snapshot"], cwd=workdir,
                                     input=wire, text=True, capture_output=True, timeout=120, check=True)
        responses = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual([message["id"] for message in responses], [1, 2, 3])
        self.assertIn("maintenance", responses[1]["result"]["structuredContent"]["topics"])
        evaluation = responses[2]["result"]
        self.assertFalse(evaluation["isError"], evaluation)
        self.assertEqual(evaluation["structuredContent"], json.loads(evaluation["content"][0]["text"]))
        self.assertEqual(cli["rules"], evaluation["structuredContent"]["rules"])
        self.assertEqual(cli["jointArguments"], evaluation["structuredContent"]["jointArguments"])
        self.assertEqual(evaluation["structuredContent"]["case"], request["case"])

    @unittest.skipUnless(shutil.which("lake"), "Lake is required for live Lean parity")
    def test_live_lean_parity_preserves_contested_case_materials(self):
        request = evaluate(prior=True, later=True, changed=False, newInfo=True, award=True)
        request["case"] = case_record()
        request["caseContext"] = {"stage": "Interim"}
        cached = self.successful(request, "--engine", "snapshot", "-")
        live = self.successful(request, "--engine", "live", "-")
        self.assertEqual(live["engine"]["mode"], "live-lean")
        for key in ("facts", "rules", "jointArguments", "case", "caseContext", "assumptionNotes"):
            self.assertEqual(live[key], cached[key])


if __name__ == "__main__":
    unittest.main()
