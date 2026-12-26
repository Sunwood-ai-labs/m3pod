import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import m3pod


class TestM3PodCLI(unittest.TestCase):
    def test_preview_ports(self):
        cmd = m3pod.build_create_command("demo", preview_ports=[1, 65535])
        self.assertEqual([cmd[i + 1] for i, arg in enumerate(cmd) if arg == "-p"],
                         ["127.0.0.1::6080", "127.0.0.1::1", "127.0.0.1::65535"])
        for port in (0, 65536, True, 1.5, "80"):
            with self.subTest(port=port), self.assertRaises(ValueError):
                m3pod.build_create_command("demo", preview_ports=[port])

    @mock.patch("m3pod.run_cmd")
    def test_create_preview_urls(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 0, f"127.0.0.1:{port}".encode())
                           for port in (0, 0, 41000, 41001, 41002)]
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(m3pod.main(["create", "demo", "--preview-port", "80",
                                         "--preview-port", "3000"]), 0)
        self.assertEqual([c.args[0][-1] for c in run.call_args_list[2:]],
                         ["6080/tcp", "80/tcp", "3000/tcp"])
        for port in (41001, 41002):
            self.assertIn(f"http://127.0.0.1:{port}", out.getvalue())

    def test_thread_lifecycle(self):
        bridge = mock.Mock()
        row = {"thread_id": "t", "worker": "demo", "status": "created"}
        bridge.attach_thread.return_value = row
        bridge.list_threads.return_value = [row]
        bridge.detach_thread.return_value = dict(row, status="detached")
        with mock.patch.dict(sys.modules, thread_bridge=bridge):
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(m3pod.main(["thread", "attach", "t", "--image", "img",
                    "--repo", "url", "--branch", "dev", "--preview-port", "80",
                    "--display", "--json"]), 0)
                self.assertEqual(json.loads(out.getvalue()), row)
            bridge.attach_thread.assert_called_once_with("t", image="img", repo="url",
                branch="dev", preview_ports=[80], display=True)
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(m3pod.main(["thread", "ls", "--json"]), 0)
                self.assertEqual(json.loads(out.getvalue()), [row])
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(m3pod.main(["thread", "detach", "t", "--purge-volume"]), 0)
                self.assertIn("detached", out.getvalue())
            bridge.detach_thread.assert_called_once_with("t", purge_volume=True)

    def test_thread_exec(self):
        bridge = mock.Mock()
        bridge.exec_in_thread.return_value = (7, "out", "err")
        with mock.patch.dict(sys.modules, thread_bridge=bridge), mock.patch(
            "sys.stdout", new_callable=io.StringIO
        ) as out, mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(m3pod.main(["thread", "exec", "t", "--", "ls", "-l"]), 7)
        bridge.exec_in_thread.assert_called_once_with("t", ["ls", "-l"])
        self.assertEqual((out.getvalue(), err.getvalue()), ("out", "err"))

    def test_mcp(self):
        server = mock.Mock()
        with mock.patch.dict(sys.modules, mcp_server=server):
            self.assertEqual(m3pod.main(["mcp"]), 0)
        server.serve_stdio.assert_called_once_with()

    def test_mcp_http(self):
        server = mock.Mock()
        with mock.patch.dict(sys.modules, mcp_server=server):
            self.assertEqual(m3pod.main(["mcp", "--http", "--port", "19444", "--token", "tok"]), 0)
        server.serve_http.assert_called_once_with(port=19444, token="tok", require_auth=True)
        server.serve_stdio.assert_not_called()

    def test_git_push_dry_run(self):
        broker = mock.Mock()
        remote = "https://example.org/a.git"
        other = "https://example.org/b.git"
        broker.broker_push.return_value = dict(status="dry_run", branch="feat/ui",
                                               commit="abc123", remote=remote)
        with mock.patch.dict(sys.modules, git_broker=broker), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(m3pod.main([
                "git", "push", "demo", "--branch", "feat/ui", "--remote", remote,
                "--allow-prefix", "feat/", "--allow-prefix", "fix/",
                "--allow-repo", remote, "--allow-repo", other, "--dry-run"]), 0)
        broker.broker_push.assert_called_once_with(
            "demo", "feat/ui", remote, repo_dir="/workspace/repo",
            allowed_prefixes=("feat/", "fix/"), allowed_repos=[remote, other], dry_run=True)
        for value in broker.broker_push.return_value.values():
            self.assertIn(value, out.getvalue())

    def test_git_push_denied(self):
        broker = mock.Mock(PolicyError=ValueError)
        broker.broker_push.side_effect = ValueError("protected branch")
        with mock.patch.dict(sys.modules, git_broker=broker), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(m3pod.main(["git", "push", "demo", "--branch", "main",
                                         "--remote", "https://example.org/a.git"]), 2)
        self.assertIn("protected branch", err.getvalue())

    def test_git_audit(self):
        for flags, limit, rows in [([], 20, []), (["--limit", "2"], 2, [
                {"status": "pushed"}, {"status": "denied"}])]:
            broker = mock.Mock()
            broker.read_audit_log.return_value = rows
            with self.subTest(flags=flags), mock.patch.dict(sys.modules, git_broker=broker), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(m3pod.main(["git", "audit", *flags]), 0)
                broker.read_audit_log.assert_called_once_with(limit=limit)
                lines = out.getvalue().splitlines()
                self.assertEqual(len(lines), len(rows) or 1)
                if rows:
                    for row, line in zip(rows, lines):
                        self.assertIn(row["status"], line)
                else:
                    self.assertIn("No audit", lines[0])

    def test_router(self):
        for flags, port, token, require_auth in [
            ([], 18443, None, True),
            (["--port", "19000", "--token", "secret"], 19000, "secret", True),
            (["--no-auth"], 18443, None, False),
        ]:
            router = mock.Mock()
            with self.subTest(flags=flags), mock.patch.dict(sys.modules, {"router": router}):
                self.assertEqual(m3pod.main(["router", *flags]), 0)
                router.run_router.assert_called_once_with(
                    port=port, token=token, require_auth=require_auth)

    def test_build_features(self):
        parser = m3pod.build_parser()
        for flag, key in [("--playwright", "INSTALL_PLAYWRIGHT"),
                          ("--agents", "INSTALL_AGENTS"), ("--cjk-fonts", "ENABLE_CJK_FONTS")]:
            cmd = m3pod.build_image_command(parser.parse_args(["build", flag]))
            self.assertEqual(cmd[-3:-1], ["--build-arg", key + "=1"])
            self.assertEqual(cmd.count("--build-arg"), 2)
        self.assertEqual(m3pod.build_image_command(parser.parse_args(["build"])).count("--build-arg"), 1)

    @mock.patch("m3pod.run_cmd")
    def test_stats(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 0, b"one\ntwo\n"),
                           subprocess.CompletedProcess([], 0)]
        self.assertEqual(m3pod.main(["stats"]), 0)
        self.assertEqual(run.call_args_list, [
            mock.call([m3pod.podman_bin(), "ps", "--filter", "label=m3pod.managed=true",
                       "--format", "{{.Names}}"], capture=True, check=False),
            mock.call([m3pod.podman_bin(), "stats", "--no-stream", "one", "two"], check=False)])

    @mock.patch("m3pod.run_cmd")
    def test_stats_empty(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b"")
        with mock.patch("builtins.print") as output:
            self.assertEqual(m3pod.main(["stats"]), 0)
            output.assert_called_once_with("No running m3pod workers.")
        run.assert_called_once()

    @mock.patch("m3pod.run_cmd")
    def test_info(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, b'[{"State":{"Status":"running"},"ImageName":"test-img","Mounts":[{"Destination":"/workspace","Name":"vol1"}]}]'),
            subprocess.CompletedProcess([], 0, b"127.0.0.1:41234")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch(
                "m3pod.checkpoints_dir", return_value=Path(tmp)), mock.patch("builtins.print") as output:
            (Path(tmp) / "saved.tar.gz").touch()
            (Path(tmp) / "ignored.txt").touch()
            self.assertEqual(m3pod.main(["info", "demo"]), 0)
            for value in ["running", "test-img", "vol1", "41234", "Checkpoints: 1"]:
                self.assertIn(value, str(output.call_args_list))
        self.assertEqual(run.call_args_list[0].args[0],
                         [m3pod.podman_bin(), "container", "inspect", "m3pod-worker-demo"])
        self.assertEqual(run.call_args.args[0], [m3pod.podman_bin(), "port", "m3pod-worker-demo", "6080/tcp"])

    @mock.patch("m3pod.run_cmd")
    def test_prune(self, run):
        run.return_value = subprocess.CompletedProcess([], 0)
        self.assertEqual(m3pod.main(["prune"]), 0)
        podman = m3pod.podman_bin()
        self.assertEqual(run.call_args_list, [
            mock.call([podman, "container", "prune", "--force", "--filter", "label=m3pod.managed=true"], check=False),
            mock.call([podman, "image", "prune", "--force"], check=False),
            mock.call([podman, "system", "df"], check=False)])

    def test_version(self):
        for flag in ("--version", "-V"):
            with self.subTest(flag=flag):
                result = subprocess.run(
                    [sys.executable, m3pod.__file__, flag],
                    capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"m3pod {m3pod.VERSION}\n")
                self.assertEqual(result.stderr, "")

    def test_display_stop_viewer_only(self):
        args = m3pod.build_parser().parse_args(["display", "stop", "demo", "--viewer-only"])
        self.assertIs(args.func, m3pod.cmd_display)
        self.assertEqual((args.action, args.name), ("stop", "demo"))
        self.assertTrue(args.viewer_only)

    def test_destroy_purge_volume_is_opt_in(self):
        parser = m3pod.build_parser()
        self.assertFalse(parser.parse_args(["destroy", "demo"]).purge_volume)
        args = parser.parse_args(["destroy", "demo", "--purge-volume"])
        self.assertIs(args.func, m3pod.cmd_destroy)
        self.assertEqual(args.name, "demo")
        self.assertTrue(args.purge_volume)

    def test_build_platform(self):
        args = m3pod.build_parser().parse_args(["build", "--platform", "linux/arm64"])
        self.assertIs(args.func, m3pod.cmd_build)
        self.assertEqual(args.platform, "linux/arm64")

    def test_validate_worker_name(self):
        self.assertEqual(m3pod.validate_worker_name("frontend"), "frontend")
        self.assertEqual(m3pod.validate_worker_name("task-01_ui"), "task-01_ui")
        for bad in ["", "Upper", "../escape", "bad name", "-leading"]:
            with self.assertRaises(ValueError):
                m3pod.validate_worker_name(bad)

    def test_validate_checkpoint_name(self):
        self.assertEqual(m3pod.validate_checkpoint_name("cp-20261226"), "cp-20261226")
        self.assertEqual(m3pod.validate_checkpoint_name("v1.0_pre"), "v1.0_pre")
        for bad in ["", "../etc", "a/b", "has space"]:
            with self.assertRaises(ValueError):
                m3pod.validate_checkpoint_name(bad)

    def test_build_create_command_security_defaults(self):
        cmd = m3pod.build_create_command("frontend")
        joined = " ".join(cmd)

        # Must bind noVNC exclusively to loopback
        self.assertIn("127.0.0.1::6080", cmd)
        # Must isolate workspace to named volume
        self.assertIn("m3pod-ws-frontend:/workspace", cmd)
        # Must apply resource limits and no-new-privileges
        self.assertIn("no-new-privileges:true", cmd)
        self.assertIn("--cpus", cmd)
        self.assertIn("--memory", cmd)
        self.assertIn("--pids-limit", cmd)
        self.assertIn("--shm-size", cmd)
        self.assertIn("/tmp:rw,size=1g", cmd)
        # Must never mount host SSH keys or container sockets
        self.assertNotIn(".ssh", joined)
        self.assertNotIn("podman.sock", joined)
        self.assertNotIn("docker.sock", joined)
        self.assertNotIn("--privileged", cmd)

    def test_build_create_command_fixed_port_and_display(self):
        cmd = m3pod.build_create_command("ui", novnc_port=16080, auto_display=True)
        self.assertIn("127.0.0.1:16080:6080", cmd)
        self.assertIn("M3POD_AUTO_DISPLAY=1", cmd)

    def test_checkpoints_and_missing_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"M3POD_HOME": tmp}):
                cp_dir = m3pod.checkpoints_dir("demo")
                cp_dir.mkdir(parents=True, exist_ok=True)
                (cp_dir / "cp-001.tar.gz").write_bytes(b"fake-tar")

                parser = m3pod.build_parser()
                args_list = parser.parse_args(["checkpoints", "demo"])
                self.assertEqual(m3pod.cmd_checkpoints(args_list), 0)

                args_missing = parser.parse_args(["restore", "demo", "does-not-exist"])
                self.assertEqual(m3pod.cmd_restore(args_missing), 1)


if __name__ == "__main__":
    unittest.main()
