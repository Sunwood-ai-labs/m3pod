import asyncio
import json
import unittest
from unittest.mock import patch

import router


class RouterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        backend = await asyncio.start_server(self.backend, "127.0.0.1", 0)
        self.addCleanup(backend.close)
        self.worker = dict(name="demo-a", container="m3pod-worker-demo-a",
                           status="Up", image="worker", novnc_port=backend.sockets[0].getsockname()[1])
        mock = patch.object(router, "discover_workers", return_value=[self.worker])
        mock.start()
        self.addCleanup(mock.stop)
        self.server = await router.start_router(0, "secret")
        self.addCleanup(self.server.close)
        self.port = self.server.sockets[0].getsockname()[1]

    async def backend(self, reader, writer):
        try:
            self.request = await reader.readuntil(b"\r\n\r\n")
            if b"Upgrade: websocket" in self.request:
                writer.write(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
                writer.write(await reader.readexactly(4))
            else:
                writer.write(b"HTTP/1.1 200 OK\r\n\r\n" + self.request.split()[1])
            await writer.drain()
        finally:
            writer.close()

    async def get(self, path, headers="Authorization: Bearer secret", upgrade=False):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        try:
            writer.write(f"GET {path} HTTP/1.1\r\nHost: app.test\r\n{headers}\r\n\r\n".encode())
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 3)
            if upgrade:
                self.assertIn(b"101 Switching Protocols", head)
                writer.write(b"\x00\xffab")
                return await asyncio.wait_for(reader.readexactly(4), 3)
            return int(head.split()[1]), head, await asyncio.wait_for(reader.read(), 3)
        finally:
            writer.close()
            await writer.wait_closed()

    async def test_auth(self):
        self.assertEqual((await self.get("/", ""))[0], 401)
        code, head, _ = await self.get("/?token=secret&x=1", "")
        self.assertEqual(code, 302)
        self.assertIn(b"Location: /?x=1\r\n", head)
        self.assertIn(b"Set-Cookie: m3pod_token=secret; HttpOnly; SameSite=Strict; Path=/", head)
        cookie = "Cookie: m3pod_token=secret"
        for path in ("/", "/sessions/"):
            code, _, page = await self.get(path, cookie)
            self.assertEqual(code, 200)
            self.assertIn(b"/sessions/demo-a/vnc.html?path=sessions/demo-a/websockify", page)
        code, _, body = await self.get("/api/sessions", cookie)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body), [self.worker])

    async def test_origin(self):
        for host, expected in (("evil.ts.net.example", 403), ("app.test", 200),
                               ("localhost:8080", 200), ("pod.tail.ts.net", 200)):
            headers = f"Cookie: m3pod_token=secret\r\nOrigin: https://{host}"
            self.assertEqual((await self.get("/", headers))[0], expected)

    async def test_proxy(self):
        code, _, body = await self.get("/sessions/demo-a/vnc.html?resize=scale")
        self.assertEqual((code, body), (200, b"/vnc.html?resize=scale"))
        self.assertNotIn(b"secret", self.request)

    async def test_upgrade(self):
        headers = "Cookie: m3pod_token=secret\r\nConnection: Upgrade\r\nUpgrade: websocket"
        data = await self.get("/sessions/demo-a/websockify", headers, True)
        self.assertEqual(data, b"\x00\xffab")
        self.assertIn(b"GET /websockify HTTP/1.1", self.request)
        self.assertNotIn(b"secret", self.request)

    async def test_missing(self):
        self.assertEqual((await self.get("/sessions/unknown/vnc.html"))[0], 404)
        self.worker["novnc_port"] = None
        self.assertEqual((await self.get("/sessions/demo-a/vnc.html"))[0], 404)

    @patch("router.subprocess.run")
    def test_discovery(self, run):
        run.return_value.stdout = json.dumps([dict(Names=[self.worker["container"]],
            Labels={"m3pod.worker": "demo-a"}, Status="Up", Image="worker",
            Ports=[dict(container_port=6080, host_port=self.worker["novnc_port"], protocol="tcp")])])
        self.assertEqual(router.discover_workers(), [self.worker])
