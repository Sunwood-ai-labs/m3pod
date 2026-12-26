"""Newline-delimited JSON-RPC server for M3 Code."""
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import git_broker
import m3pod
import thread_bridge as bridge


def _tool(name, description, required, **fields):
    properties = {}
    for key, kind in fields.items():
        if kind.endswith("[]"):
            properties[key] = {"type": "array", "items": {"type": kind[:-2]}}
        else:
            properties[key] = {"type": kind}
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": properties,
                            "required": required, "additionalProperties": False}}


TOOLS = [
    _tool("m3pod_thread_attach", "Create, start or reuse a thread worker.", ["thread_id"],
          thread_id="string", repo="string", branch="string", preview_ports="integer[]",
          display="boolean"),
    _tool("m3pod_thread_exec", "Execute an argument vector in a worker.", ["thread_id", "command"],
          thread_id="string", command="string[]"),
    _tool("m3pod_thread_list", "List registered thread workers.", []),
    _tool("m3pod_thread_detach", "Remove a worker, optionally deleting its volume.",
          ["thread_id"], thread_id="string", purge_volume="boolean"),
    _tool("m3pod_git_push", "Push through the host Git broker.", ["worker", "branch", "remote"],
          worker="string", branch="string", remote="string", dry_run="boolean"),
]


def _call(name, args):
    schema = next((t["inputSchema"] for t in TOOLS if t["name"] == name), None)
    if schema is None:
        raise ValueError("Unknown tool")
    fields = schema["properties"]
    if not isinstance(args, dict) or args.keys() - fields.keys() or set(schema["required"]) - args.keys():
        raise ValueError("Invalid tool arguments")
    types = {"string": str, "boolean": bool, "array": list, "integer": int}
    for key, value in args.items():
        spec = fields[key]
        if type(value) is not types[spec["type"]] or (
            "items" in spec and any(type(x) is not types[spec["items"]["type"]] for x in value)
        ):
            raise ValueError(f"Invalid type for {key}")
    if name == "m3pod_thread_exec":
        code, out, err = bridge.exec_in_thread(**args)
        return dict(returncode=code, stdout=out, stderr=err), code != 0
    if name == "m3pod_git_push":
        result = git_broker.broker_push(args["worker"], args["branch"], args["remote"],
                                        dry_run=args.get("dry_run", False))
        return result, result["status"] not in ("dry_run", "pushed")
    handler = {"m3pod_thread_attach": bridge.attach_thread,
               "m3pod_thread_list": bridge.list_threads,
               "m3pod_thread_detach": bridge.detach_thread}[name]
    return handler(**args), False


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle_request(req):
    if (not isinstance(req, dict) or req.get("jsonrpc") != "2.0"
            or not isinstance(req.get("method"), str)):
        return _error(None, -32600, "Invalid request")
    method = req["method"]
    if "id" not in req or method == "notifications/initialized":
        return None
    rid = req["id"]
    params = req.get("params", {})
    if not isinstance(params, dict):
        return _error(rid, -32602, "Invalid params")
    if method == "initialize":
        requested = params.get("protocolVersion", "2024-11-05")
        version = "2024-11-05" if requested == "2024-11-05" else "2025-03-26"
        result = {"protocolVersion": version, "capabilities": {"tools": {}},
                  "serverInfo": {"name": "m3pod", "version": m3pod.VERSION}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            data, failed = _call(params.get("name"), params.get("arguments", {}))
            text = json.dumps(data)
        except Exception as exc:
            failed = True
            # Subprocess errors may include private command arguments.
            text = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return _error(rid, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve_stdio():
    for line in sys.stdin:
        try:
            response = handle_request(json.loads(line))
        except (ValueError, RecursionError):
            response = _error(None, -32700, "Parse error")
        except Exception:
            response = _error(None, -32603, "Internal error")
        if response is not None:
            print(json.dumps(response), flush=True)


def _allowed_origin(origin, host):
    if origin is None:
        return True
    try:
        parsed = urlsplit(origin)
        name = parsed.hostname
        port = parsed.port
    except ValueError:
        return False
    if (parsed.scheme not in ("http", "https") or not name or parsed.username is not None
            or parsed.path or parsed.query or parsed.fragment or port == 0):
        return False
    return (parsed.netloc.lower() == host.lower() or name in ("127.0.0.1", "localhost")
            or name.endswith(".ts.net"))


class _McpHandler(BaseHTTPRequestHandler):
    def _reply(self, status, body="", content_type=None, session=None):
        data = body.encode()
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        if session:
            self.send_header("Mcp-Session-Id", session)
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _dispatch(self):
        if self.path.partition("?")[0] != "/mcp":
            return self._reply(404)
        server = self.server
        if server.token is not None and not secrets.compare_digest(
                self.headers.get("Authorization", "").encode(), f"Bearer {server.token}".encode()):
            return self._reply(401)
        if not _allowed_origin(self.headers.get("Origin"), self.headers.get("Host", "")):
            return self._reply(403)

        session = self.headers.get("Mcp-Session-Id")
        with server.session_lock:
            unknown = session not in server.sessions
            if self.command == "DELETE":
                server.sessions.discard(session)
        if self.command == "DELETE":
            return self._reply(404 if unknown else 200)
        if session is not None and unknown:
            return self._reply(404)
        if self.command == "GET":
            return self._reply(200, ": m3pod streamable mcp ready\n\n", "text/event-stream")

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                raise ValueError
            if length > 8 * 1024 * 1024:
                return self._reply(413)
            request = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            return self._reply(400, json.dumps(_error(None, -32700, "Parse error")), "application/json")
        response = handle_request(request)
        if response is None:
            return self._reply(202)
        issued = None
        if "result" in response and request["method"] == "initialize":
            issued = secrets.token_hex(16)
            with server.session_lock:
                server.sessions.add(issued)
        body = json.dumps(response)
        if "text/event-stream" in self.headers.get("Accept", "").lower():
            return self._reply(200, f"event: message\ndata: {body}\n\n", "text/event-stream", issued)
        self._reply(200, body, "application/json", issued)

    do_GET = do_POST = do_DELETE = _dispatch


def create_http_server(port=18444, token=None, require_auth=True):
    server = ThreadingHTTPServer(("127.0.0.1", port), _McpHandler)
    server.token = (token or secrets.token_urlsafe(24)) if require_auth else None
    server.sessions = set()
    server.session_lock = threading.Lock()
    return server


def serve_http(port=18444, token=None, require_auth=True):
    with create_http_server(port, token, require_auth) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"MCP: {url}/mcp", file=sys.stderr)
        print(f"Token: {server.token or 'authentication disabled'}", file=sys.stderr)
        print(f"tailscale serve --bg {url}", file=sys.stderr, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    serve_stdio()
