import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import m3pod


class TestM3PodCLI(unittest.TestCase):
    def test_version(self):
        for flag in ("--version", "-V"):
            with self.subTest(flag=flag):
                result = subprocess.run(
                    [sys.executable, m3pod.__file__, flag],
                    capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "m3pod 0.1.0\n")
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
