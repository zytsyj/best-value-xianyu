import asyncio
import json
import subprocess
import sys
import unittest
from pathlib import Path


PLUGIN_DIR = Path(__file__).resolve().parents[1] / "plugins" / "best-value-xianyu"
sys.path.insert(0, str(PLUGIN_DIR))

from server import MCPServer, TOOLS  # noqa: E402
from xianyu_adapter import AdapterError  # noqa: E402


class FakeAdapter:
    async def login(self, arguments):
        return {
            "status": "success",
            "logged_in": True,
            "timeout_seconds": arguments.get("timeout_seconds", 180),
        }

    async def status(self):
        return {"status": "success", "logged_in": True}

    async def search(self, arguments):
        if arguments.get("keyword") == "fail":
            raise AdapterError("challenge_required", "stop")
        return {"status": "success", "items": [], "query": arguments["keyword"]}


class ServerTests(unittest.TestCase):
    def test_initialize_and_tools(self):
        server = MCPServer(FakeAdapter())
        initialized = asyncio.run(
            server.dispatch(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18"},
                }
            )
        )
        self.assertEqual(initialized["result"]["protocolVersion"], "2025-06-18")
        listed = asyncio.run(
            server.dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        )
        self.assertEqual(listed["result"]["tools"], TOOLS)
        by_name = {tool["name"]: tool for tool in TOOLS}
        self.assertTrue(by_name["xianyu_status"]["annotations"]["readOnlyHint"])
        self.assertTrue(by_name["xianyu_search"]["annotations"]["readOnlyHint"])
        self.assertFalse(by_name["xianyu_login"]["annotations"]["readOnlyHint"])

    def test_tool_errors_are_structured(self):
        server = MCPServer(FakeAdapter())
        response = asyncio.run(
            server.dispatch(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "xianyu_search", "arguments": {"keyword": "fail"}},
                }
            )
        )
        payload = response["result"]
        self.assertTrue(payload["isError"])
        self.assertEqual(payload["structuredContent"]["code"], "challenge_required")

    def test_status_rejects_arguments(self):
        server = MCPServer(FakeAdapter())
        response = asyncio.run(
            server.dispatch(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "xianyu_status", "arguments": {"extra": 1}},
                }
            )
        )
        self.assertTrue(response["result"]["isError"])
        self.assertEqual(
            response["result"]["structuredContent"]["code"], "invalid_arguments"
        )

    def test_explicit_login_tool(self):
        server = MCPServer(FakeAdapter())
        response = asyncio.run(
            server.dispatch(
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "xianyu_login",
                        "arguments": {"timeout_seconds": 120},
                    },
                }
            )
        )
        self.assertTrue(response["result"]["structuredContent"]["logged_in"])
        self.assertEqual(
            response["result"]["structuredContent"]["timeout_seconds"], 120
        )

    def test_stdio_wire_protocol(self):
        request = json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/list"}) + "\n"
        completed = subprocess.run(
            [sys.executable, str(PLUGIN_DIR / "server.py")],
            input=request,
            text=True,
            capture_output=True,
            check=True,
        )
        response = json.loads(completed.stdout)
        self.assertEqual(response["id"], 9)
        self.assertEqual(len(response["result"]["tools"]), 3)
        self.assertEqual(completed.stderr, "")


if __name__ == "__main__":
    unittest.main()
