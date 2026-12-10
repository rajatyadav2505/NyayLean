"""Exercise caller-defined arguments through the same tool that MCP clients invoke."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from mcp_server import call_tool, tool_catalog


class AgentInferenceTransport(unittest.TestCase):
    def test_inference_and_counterexample_over_mcp(self):
        tool = next(tool for tool in tool_catalog() if tool["name"] == "nyaylean_query")
        refs = [branch["$ref"] for branch in tool["inputSchema"]["oneOf"]]
        self.assertIn("#/$defs/checkInference", refs)
        request = json.loads((ROOT / "examples/agents/check-inference.request.json").read_text())
        result = call_tool({"name": "nyaylean_query", "arguments": request}, True, "snapshot")
        self.assertFalse(result["isError"], result["content"])
        output = result["structuredContent"]
        self.assertEqual(output, json.loads(result["content"][0]["text"]))
        self.assertEqual(output["operation"], "checkInference")
        self.assertEqual(output["legalAcceptance"], "unresolved")
        self.assertEqual(output["priorUse"], "unresolved")

        proposal = copy.deepcopy(request)
        proposal["atoms"] = {"A": "First proposition", "B": "Second proposition"}
        proposal["facts"] = {}
        proposal["legalPremises"] = [{"source": "Fictional authority for test", "pinpoint": "p. 1",
                                     "expression": {"atom": "A"}}]
        proposal["conclusion"] = {"atom": "B"}
        response = call_tool({"name": "nyaylean_query", "arguments": proposal}, True, "snapshot")
        self.assertFalse(response["isError"], response["content"])
        self.assertEqual(response["structuredContent"]["status"], "counterexample")
        self.assertEqual(response["structuredContent"]["counterexample"], {"A": True, "B": False})
