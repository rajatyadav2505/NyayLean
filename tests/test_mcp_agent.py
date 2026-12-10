"""Check the local stdio transport, including the failure path for a bad intake."""
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from mcp_server import serve


class AgentTransport(unittest.TestCase):
    def test_real_stdio_handshake_and_discovery(self):
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "clientInfo": {"name": "test", "version": "1"}, "capabilities": {}}}
        messages = [
            init, {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nyaylean_discover"}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
                "name": "nyaylean_query", "arguments": {"schemaVersion": "1.0", "operation": "invalid"}}},
        ]
        output = io.StringIO()
        serve(io.StringIO("\n".join(map(json.dumps, messages)) + "\n"), output)
        result = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([packet["id"] for packet in result], [1, 2, 3, 4])
        self.assertEqual(result[0]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual({tool["name"] for tool in result[1]["result"]["tools"]},
                         {"nyaylean_discover", "nyaylean_query"})
        discover = result[2]["result"]
        self.assertFalse(discover["isError"])
        self.assertEqual(discover["structuredContent"], json.loads(discover["content"][0]["text"]))
        self.assertIn("maintenance", discover["content"][0]["text"])
        self.assertTrue(result[3]["result"]["isError"])

    def test_malformed_frame_does_not_terminate_session(self):
        output = io.StringIO()
        serve(io.StringIO('!\n{"jsonrpc":"2.0","id":"a","method":"ping"}\n'), output)
        first, second = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(first["error"]["code"], -32700)
        self.assertEqual(second, {"jsonrpc": "2.0", "id": "a", "result": {}})
