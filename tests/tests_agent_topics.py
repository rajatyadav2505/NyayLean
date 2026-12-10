"""A public topic file must be independently usable with the registered path tokens."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublishedTopics(unittest.TestCase):
    def test_export_matches_discovery_and_every_registered_route(self):
        spec = json.loads((ROOT / "data/arguments/rules.json").read_text())
        paths = json.loads((ROOT / "web/paths.json").read_text())
        joints = json.loads((ROOT / "web/combinations.json").read_text())
        discovery = subprocess.run(
            [sys.executable, str(ROOT / "scripts/agent_protocol.py"), "-"],
            input='{"schemaVersion":"1.0","operation":"discover"}', text=True, capture_output=True, check=True,
        )
        links = json.loads(discovery.stdout)["publishedData"]
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(ROOT / "scripts/site.py"), "--preview", "--dest", tmp],
                           cwd=ROOT, check=True, capture_output=True, text=True)
            output = Path(tmp) / "web/agent-topics"
            index = json.loads((output / "index.json").read_text())
            self.assertTrue(links["topicIndex"].endswith("/web/agent-topics/index.json"))
            self.assertEqual(set(index["topics"]), set(spec["topics"]))
            self.assertEqual(set(links["topics"]), set(spec["topics"]))
            for topic, definition in spec["topics"].items():
                with self.subTest(topic=topic):
                    item = index["topics"][topic]
                    self.assertEqual(item["url"], links["topics"][topic])
                    self.assertTrue(item["url"].endswith(f"/web/agent-topics/{topic}.json"))
                    pack = json.loads((output / (topic + ".json")).read_text())
                    self.assertEqual(pack["provenance"], index["provenance"])
                    self.assertEqual(pack["provenance"]["mode"], "published-paths")
                    self.assertEqual(pack["facts"], definition["facts"])
                    self.assertEqual(pack["jointArguments"], joints.get(topic, []))
                    self.assertEqual(item["jointCount"], len(pack["jointArguments"]))
                    expected = {k: r for k, r in spec["rules"].items() if r["topic"] == topic}
                    self.assertEqual(item["ruleCount"], len(expected))
                    self.assertEqual(set(pack["rules"]), set(expected))
                    for key, original in expected.items():
                        rule = pack["rules"][key]
                        self.assertEqual(rule["paths"], paths[key])
                        self.assertEqual(rule["counterargument"], original["counter"])
                        self.assertEqual(rule["evidenceNeeded"], original["evidence"])
                        self.assertEqual(rule["pinpoint"], original["pinpoint"])
                        self.assertEqual(pack["sources"][rule["sourceId"]], spec["sources"][original["source"]])
                        for route in rule["paths"]:
                            for token in route:
                                prefix, identifier = token.split(":", 1)
                                self.assertIn(identifier, pack["facts"] if prefix == "f" else pack["rules"])


if __name__ == "__main__":
    unittest.main()

