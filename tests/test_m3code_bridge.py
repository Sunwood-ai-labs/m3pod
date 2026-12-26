import http.client
import threading
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import m3pod
import mcp_server
import thread_bridge as bridge


class BridgeTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.enterContext(patch.object(m3pod, "state_dir", return_value=Path(home.name)))
        self.state = None
        self.run = self.enterContext(patch.object(m3pod, "run_cmd", side_effect=self.podman))

    def podman(self, cmd, *, capture, check=True):
        self.assertTrue(capture)
        code, out = 0, b""
        if cmd[1] == "inspect":
            code, out = int(self.state is None), self.state or b""
        elif cmd[1] in ("run", "start"):
            self.state = b"true"
        elif cmd[1] == "port":
            out = b"127.0.0.1:41000" if cmd[-1] == "6080/tcp" else b"127.0.0.1:42000"
        elif cmd[1] == "exec":
            out = b"ok"
        return subprocess.CompletedProcess(cmd, code, out, b"")

    def test_names(self):
        for value in ("thread:ABC", "x" * 500, "!!!", "\u65e5", "a-b-c"):
            worker = bridge.worker_name_for_thread(value)
            self.assertEqual(worker, bridge.worker_name_for_thread(value))
            self.assertRegex(worker, r"^t-.+-[0-9a-f]{8}$")
            self.assertTrue(m3pod.NAME_PATTERN.fullmatch(worker))
        self.assertNotEqual(bridge.worker_name_for_thread("a:b"), bridge.worker_name_for_thread("a/b"))
        with self.assertRaises(ValueError):
            bridge.worker_name_for_thread("")

    def test_lifecycle(self):
        first = bridge.attach_thread("t", preview_ports=[8000], display=True)
        self.assertEqual(first["status"], "created")
        self.assertEqual(first["novnc_url"], "http://127.0.0.1:41000/vnc.html")
        self.assertEqual(first["preview_urls"], {"8000": "http://127.0.0.1:42000"})
        self.assertEqual(bridge.list_threads(), [first])
        reused = bridge.attach_thread("t")
        self.assertEqual(reused["status"], "reused")
        self.assertEqual(reused["preview_urls"], first["preview_urls"])
        self.state = b"false"
        self.assertEqual(bridge.attach_thread("t")["status"], "started")
        self.assertEqual(bridge.exec_in_thread("t", ["pwd"]), (0, "ok", ""))
        bridge.detach_thread("t", purge_volume=True)
        self.assertEqual(bridge.list_threads(), [])
        commands = [call.args[0] for call in self.run.call_args_list]
        runs = [cmd for cmd in commands if cmd[1] == "run"]
        self.assertEqual(len(runs), 1)
        self.assertIn("127.0.0.1::8000", runs[0])
        self.assertEqual(sum(cmd[1] == "start" for cmd in commands), 1)
        self.assertEqual(commands[-2][1], "rm")
        self.assertEqual(commands[-1][1:3], ["volume", "rm"])

    def rpc(self, method, **params):
        return mcp_server.handle_request(dict(jsonrpc="2.0", id=1, method=method, params=params))["result"]

    def test_initialize_and_tools(self):
        init = self.rpc("initialize")
        self.assertEqual(init["protocolVersion"], "2024-11-05")
        self.assertEqual(init["serverInfo"], dict(name="m3pod", version=m3pod.VERSION))
        self.assertEqual({t["name"] for t in self.rpc("tools/list")["tools"]},
                         {"m3pod_thread_attach", "m3pod_thread_list", "m3pod_thread_exec",
                          "m3pod_thread_detach", "m3pod_git_push"})

    def test_tool_calls(self):
        result = self.rpc("tools/call", name="m3pod_thread_attach", arguments={"thread_id": "xyz"})
        self.assertFalse(result["isError"])
        listing = self.rpc("tools/call", name="m3pod_thread_list")
        self.assertEqual(json.loads(listing["content"][0]["text"])[0]["thread_id"], "xyz")
        self.assertTrue(self.rpc("tools/call", name="missing")["isError"])
        self.assertTrue(self.rpc("tools/call", name="m3pod_thread_detach",
                                 arguments=dict(thread_id="xyz", purge_volume="false"))["isError"])
        self.assertEqual(len(bridge.list_threads()), 1)



class HttpTests(unittest.TestCase):
    def test_streamable_http(self):
        server = mcp_server.create_http_server(port=0, token="tok")
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        headers = {}

        def send(verb, payload=None):
            conn = http.client.HTTPConnection(*server.server_address, timeout=3)
            try:
                conn.request(verb, "/mcp", json.dumps(payload) if payload else None, headers)
                response = conn.getresponse()
                return response.status, response.headers, response.read().decode()
            finally:
                conn.close()

        self.assertEqual(send("POST")[0], 401)
        headers.update(Authorization="Bearer tok", Origin="https://evil.example")
        self.assertEqual(send("GET")[0], 403)
        headers["Origin"] = "https://node.tail.ts.net"
        status, meta, body = send("GET")
        self.assertEqual((status, meta["Content-Type"], body),
                         (200, "text/event-stream", ": m3pod streamable mcp ready\n\n"))
        rpc = dict(jsonrpc="2.0", id=1, method="initialize", params={"protocolVersion": "2025-03-26"})
        status, meta, body = send("POST", rpc)
        self.assertEqual((status, meta["Content-Type"]), (200, "application/json"))
        self.assertEqual(json.loads(body)["result"]["protocolVersion"], "2025-03-26")
        self.assertRegex(meta["Mcp-Session-Id"], r"^[0-9a-f]{32}$")
        headers["Mcp-Session-Id"] = meta["Mcp-Session-Id"]
        self.assertEqual(send("POST", dict(jsonrpc="2.0", method="notifications/initialized"))[0], 202)
        headers["Accept"] = "application/json, text/event-stream"
        status, meta, body = send("POST", dict(jsonrpc="2.0", id=2, method="tools/list"))
        self.assertEqual((status, meta["Content-Type"]), (200, "text/event-stream"))
        self.assertTrue(body.startswith("event: message\ndata: ") and body.endswith("\n\n"))
        self.assertEqual(json.loads(body.split("data: ", 1)[1])["result"]["tools"], mcp_server.TOOLS)
        self.assertEqual(send("DELETE")[0], 200)
        self.assertEqual(send("DELETE")[0], 404)
