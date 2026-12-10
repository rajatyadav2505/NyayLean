"""Keep the public discovery payload consumable by clients using its JSON Schema."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from agent_protocol import handle


class AgentDiscoverySchema(unittest.TestCase):
    def test_published_data_fields_match_discovery(self):
        schema = json.loads((ROOT / "schemas/agent-response.schema.json").read_text())
        fields = schema["$defs"]["discover"]["properties"]["publishedData"]
        result = handle({"schemaVersion": "1.0", "operation": "discover"})
        published = result["publishedData"]
        self.assertLessEqual(set(fields["required"]), set(published))
        if not fields["additionalProperties"]:
            self.assertLessEqual(set(published), set(fields["properties"]))
        self.assertEqual(fields["properties"]["topicIndex"]["type"], "string")
        self.assertEqual(fields["properties"]["topics"]["additionalProperties"]["type"], "string")
        self.assertEqual(set(published["topics"]), set(result["topics"]))


if __name__ == "__main__":
    unittest.main()
