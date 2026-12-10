#!/usr/bin/env python3
"""Serve the versioned NyayLean agent interface over local MCP stdio."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from agent_protocol import AgentError, read_json_request

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def tool_catalog():
    schema = json.loads((ROOT / "schemas/agent-request.schema.json").read_text())
    return [
        {"name": "nyaylean_discover", "description": "List the modeled Indian-law topics and the precise fact identifiers to use for a litigant's case.",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "nyaylean_query", "description": "Use discover to list topics, evaluate to enumerate arguments for a case, or checkInference to test a caller’s own cited premises and conclusion. Results identify the engine mode and any counterexample to the proposed inference.",
         "inputSchema": {"type": "object", **schema}},
    ]


def call_tool(params, structured, engine="live"):
    name = params.get("name")
    arguments = params.get("arguments", {})
    if not isinstance(arguments, dict):
        raise RpcError(-32602, "Tool arguments must be a JSON object")
    if name == "nyaylean_discover":
        if arguments:
            raise RpcError(-32602, "Discovery takes no arguments")
        request = {"schemaVersion": "1.0", "operation": "discover"}
    elif name == "nyaylean_query":
        request = arguments
    else:
        raise RpcError(-32602, "Unknown NyayLean tool")
    process = subprocess.run([sys.executable, str(ROOT / "scripts/agent_protocol.py"), "--engine", engine, "-"],
                             cwd=ROOT, input=json.dumps(request), text=True, capture_output=True)
    try:
        output = json.loads(process.stdout)
        if not isinstance(output, dict):
            raise ValueError("Expected an object")
    except ValueError:
        output = {"schemaVersion": "1.0", "ok": False, "error": {"code": "engine_unavailable",
                  "message": "The case engine did not return JSON. Check the pinned Lean build."}}
    result = {"content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False)}],
              "isError": process.returncode != 0 or output.get("ok") is False}
    if structured:
        result["structuredContent"] = output
    return result


class Session:
    def __init__(self, engine="live"):
        self.version = None
        self.ready = False
        self.engine = engine

    def handle(self, message):
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise RpcError(-32600, "Expected a JSON-RPC 2.0 object")
        method = message.get("method")
        if not isinstance(method, str):
            raise RpcError(-32600, "Expected a method")
        params = message.get("params", {})
        if not isinstance(params, dict):
            raise RpcError(-32602, "Expected an object for params")
        if "id" not in message:
            if method == "notifications/initialized" and self.version:
                self.ready = True
            return None
        if method == "initialize":
            if self.version:
                raise RpcError(-32600, "Session already initialized")
            proposed = params.get("protocolVersion")
            if not isinstance(proposed, str):
                raise RpcError(-32602, "Supply a protocolVersion")
            self.version = proposed if proposed in VERSIONS else VERSIONS[0]
            return {"protocolVersion": self.version, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "NyayLean", "version": "1.0"}}
        if method == "ping":
            return {}
        if not self.ready:
            raise RpcError(-32600, "Initialize the session and send notifications/initialized")
        if method == "tools/list":
            return {"tools": tool_catalog()}
        if method == "tools/call":
            return call_tool(params, self.version in VERSIONS[:2], self.engine)
        raise RpcError(-32601, "Unknown method")


def serve(stream, out, engine="live"):
    session = Session(engine)
    for line in stream:
        if not line.strip():
            continue
        request_id = None
        message = None
        try:
            try:
                message = read_json_request(line)
            except AgentError:
                raise RpcError(-32700, "Invalid JSON") from None
            if isinstance(message, dict):
                request_id = message.get("id")
            result = session.handle(message)
            if result is None:
                continue
            packet = {"result": result}
        except RpcError as error:
            if isinstance(message, dict) and "id" not in message and isinstance(message.get("method"), str):
                continue
            packet = {"error": {"code": error.code, "message": str(error)}}
        out.write(json.dumps({"jsonrpc": "2.0", "id": request_id, **packet}) + "\n")
        out.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("live", "snapshot"), default="live",
                        help="live runs Lean for each evaluation; snapshot uses the bundled enumeration")
    serve(sys.stdin, sys.stdout, parser.parse_args().engine)
