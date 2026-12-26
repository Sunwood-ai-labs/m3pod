"""Loopback noVNC gateway for Tailscale Serve."""
import asyncio
import json
import re
import secrets
import subprocess
from contextlib import suppress
from functools import partial
from html import escape
from http import HTTPStatus
from urllib.parse import parse_qsl, urlencode, urlsplit

import m3pod

HOST = "127.0.0.1"


def discover_workers():
    result = subprocess.run(
        [m3pod.podman_bin(), "ps", "--filter", f"label={m3pod.LABEL_MANAGED}", "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", check=True, timeout=10)
    workers = []
    for row in json.loads(result.stdout) or []:
        labels = row.get("Labels") or {}
        names = row.get("Names") or [""]
        container = names[0] if isinstance(names, list) else names
        name = labels.get("m3pod.worker") or container.removeprefix(m3pod.CONTAINER_PREFIX)
        if not m3pod.NAME_PATTERN.fullmatch(name):
            continue
        port = None
        for mapping in row.get("Ports") or []:
            if (str(mapping.get("container_port")) == "6080"
                    and mapping.get("protocol", "tcp") == "tcp"
                    and mapping.get("host_port")):
                port = int(mapping["host_port"])
                break
        workers.append(dict(name=name, container=container, status=row.get("Status") or "Running",
                            image=row.get("Image") or labels.get("m3pod.image", ""), novnc_port=port))
    return workers


def dashboard(workers):
    cards = []
    for worker in workers:
        name = escape(worker["name"])
        port = worker["novnc_port"]
        url = f"/sessions/{name}/vnc.html?path=sessions/{name}/websockify&autoconnect=1&resize=scale"
        action = f'<a href="{escape(url)}">Open Screen <span>↗</span></a>' if port else "No port assigned"
        cards.append(f"""<article><small>● {escape(worker['status'])}</small>
        <h2>{name}</h2><p>{escape(worker['image'])}</p>
        <p>noVNC · {port or '—'}</p>{action}</article>""")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>m3pod · Sessions</title><style>
    body{background:#090A0D;color:#f6f7fa;font:16px system-ui;margin:6vh auto;padding:0 5%;max-width:1100px}
    header{border-bottom:1px solid #303541;padding-bottom:20px;font-weight:750}
    b,small{color:#FF5A36}h1{font-size:clamp(32px,5vw,52px);letter-spacing:-.045em}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:18px}
    article{background:#13161E;border:1px solid #292e39;border-radius:16px;padding:24px;overflow-wrap:anywhere}
    p,small{font:14px monospace}p{color:#b7bfce}a{display:block;background:#FF5A36;color:#090A0D;
    padding:12px 16px;border-radius:8px;text-decoration:none;font-weight:700;margin-top:28px}
    a:hover,a:focus-visible{background:#ff886c}span{float:right}
    </style><header><b>///</b> m3pod</header><h1>Sessions</h1><main>""" + (
        "".join(cards) or "<p>No running workers.</p>") + "</main></html>"


def reply(writer, code, body="", mime="text/plain", extra=""):
    data = body.encode()
    writer.write((f"HTTP/1.1 {code} {HTTPStatus(code).phrase}\r\n"
                  f"Content-Type: {mime}; charset=utf-8\r\nContent-Length: {len(data)}\r\n"
                  f"Cache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n"
                  f"{extra}Connection: close\r\n\r\n").encode() + data)


def allowed_origin(value, host):
    origin = urlsplit(value)
    if (origin.scheme not in ("http", "https") or not origin.hostname
            or origin.username is not None or origin.path or origin.query or origin.fragment
            or not re.fullmatch(r"[\w.-]+(?::[0-9]+)?", origin.netloc, re.ASCII)):
        return False
    return (origin.netloc.lower() == host.lower() or origin.hostname in (HOST, "localhost")
            or origin.hostname.endswith(".ts.net"))


async def pipe(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()


async def proxy(reader, writer, port, target, headers):
    upstream, backend = await asyncio.wait_for(asyncio.open_connection(HOST, port), 5)
    try:
        upgrade = headers.get("upgrade", "").lower() == "websocket"
        lines = [f"GET {target} HTTP/1.1", f"Host: {HOST}:{port}"]
        for key, value in headers.items():
            if key.startswith("sec-websocket-") or key in ("origin", "accept", "accept-encoding", "range"):
                lines.append(f"{key}: {value}")
        lines.extend(["Connection: Upgrade", "Upgrade: websocket"] if upgrade else ["Connection: close"])
        backend.write(("\r\n".join(lines) + "\r\n\r\n").encode("latin1"))
        await backend.drain()
        head = await asyncio.wait_for(upstream.readuntil(b"\r\n\r\n"), 15)
        writer.write(head)
        await writer.drain()
        if not upgrade or head.split(b" ", 2)[1] != b"101":
            await pipe(upstream, writer)
            return
        tasks = [asyncio.create_task(pipe(upstream, writer)), asyncio.create_task(pipe(reader, backend))]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        backend.close()


async def handle(reader, writer, *, token):
    try:
        raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        first, *lines = raw[:-4].decode("latin1").split("\r\n")
        method, target, version = first.split(" ")
        if method != "GET":
            return reply(writer, 405)
        if not re.fullmatch(r"/(?!/)[!-~]*", target) or "\\" in target or "#" in target:
            return reply(writer, 400)
        headers = {}
        for line in lines:
            key, value = line.split(":", 1)
            key = key.lower()
            if not re.fullmatch("[a-z0-9_-]+", key) or key in headers or "\n" in value or "\r" in value:
                return reply(writer, 400)
            headers[key] = value.strip()
        if "origin" in headers and not allowed_origin(headers["origin"], headers.get("host", "")):
            return reply(writer, 403)
        path, _, query = target.partition("?")
        if token is not None:
            pairs = parse_qsl(query, keep_blank_values=True)
            query_tokens = [v for k, v in pairs if k == "token"]
            if query_tokens:
                if not any(secrets.compare_digest(v.encode(), token.encode()) for v in query_tokens):
                    return reply(writer, 401)
                rest = urlencode([(k, v) for k, v in pairs if k != "token"])
                location = path + ("?" + rest if rest else "")
                return reply(writer, 302, extra=f"Location: {location}\r\n"
                             f"Set-Cookie: m3pod_token={token}; HttpOnly; SameSite=Strict; Path=/\r\n")
            cookies = dict(item.strip().partition("=")[::2] for item in headers.get("cookie", "").split(";"))
            if not (secrets.compare_digest(headers.get("authorization", "").encode(), f"Bearer {token}".encode())
                    or secrets.compare_digest(cookies.get("m3pod_token", "").encode(), token.encode())):
                return reply(writer, 401)
        workers = await asyncio.to_thread(discover_workers)
        if path in ("/", "/sessions/"):
            return reply(writer, 200, dashboard(workers), "text/html")
        if path == "/api/sessions":
            return reply(writer, 200, json.dumps(workers), "application/json")
        match = re.fullmatch(r"/sessions/([^/]+)(/.*)", path)
        if not match:
            return reply(writer, 404)
        port = next((w["novnc_port"] for w in workers if w["name"] == match[1]), None)
        if not port:
            return reply(writer, 404)
        await proxy(reader, writer, int(port), match[2] + ("?" + query if query else ""), headers)
    except (ValueError, asyncio.LimitOverrunError):
        reply(writer, 400)
    except (OSError, subprocess.SubprocessError, asyncio.IncompleteReadError):
        if not writer.is_closing():
            reply(writer, 502)
    finally:
        writer.close()
        with suppress(OSError):
            await writer.wait_closed()


async def start_router(port=18443, token=None, require_auth=True):
    if require_auth:
        if token is None:
            token = secrets.token_urlsafe(24)
        if not re.fullmatch(r"[A-Za-z0-9._~+=/-]+", token):
            raise ValueError("Expected a nonempty cookie-safe token")
    else:
        token = None
    server = await asyncio.start_server(partial(handle, token=token), HOST, port)
    url = f"http://{HOST}:{server.sockets[0].getsockname()[1]}"
    print(url + ("/?" + urlencode({"token": token}) if token else "/"), flush=True)
    print(f"tailscale serve --bg {url}", flush=True)
    return server


def run_router(port=18443, token=None, require_auth=True):
    async def serve():
        async with await start_router(port, token, require_auth) as server:
            await server.serve_forever()

    asyncio.run(serve())


if __name__ == "__main__":
    run_router()
