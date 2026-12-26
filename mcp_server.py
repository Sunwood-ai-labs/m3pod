"""Newline-delimited JSON-RPC server for M3 Code."""
import json
import sys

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
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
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


if __name__ == "__main__":
    serve_stdio()
