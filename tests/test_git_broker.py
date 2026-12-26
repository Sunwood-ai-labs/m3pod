import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import git_broker as broker
import m3pod


class PolicyTests(unittest.TestCase):
    def test_policy(self):
        for branch in ("feat/ui", "m3pod/task-1", "fix/x", "agent/x"):
            broker.validate_push_policy(branch, "repo", allowed_repos=["repo"])
        for branch in ("", "main", "master", "release/v1", "+feat/ui", "other/branch",
                       "feat/a:b", "feat/a..b", "feat/a b", "feat/a\n", "feat/\x01",
                       "feat/*", "feat/.hidden", "feat/", "feat/a.lock"):
            with self.subTest(branch=branch), self.assertRaises(broker.PolicyError):
                broker.validate_push_policy(branch, "repo")
        with self.assertRaises(broker.PolicyError):
            broker.validate_push_policy("release/v1", "repo", allowed_prefixes=("release/",))
        for repos in ([], ["other"]):
            with self.assertRaises(broker.PolicyError):
                broker.validate_push_policy("feat/ui", "repo", allowed_repos=repos)

    def test_mask_and_denial(self):
        url = "https://user:secret@example.org/repo"
        self.assertEqual(broker.sanitize_url(url), "https://***@example.org/repo")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audit/log"
            self.assertEqual(broker.read_audit_log(audit_path=path), [])
            for name, branch in (("worker", "main"), ("-bad", "feat/ui")):
                with self.assertRaises(ValueError):
                    broker.broker_push(name, branch, url, audit_path=path)
            self.assertNotIn("secret", path.read_text())
            rows = broker.read_audit_log(audit_path=path)
            self.assertEqual([row["status"] for row in rows], ["denied", "denied"])
            self.assertEqual(rows[0]["branch"], "main")
            self.assertEqual(broker.read_audit_log(1, path), rows[-1:])


def git(repo, *args, data=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True,
                          check=True, timeout=10).stdout


class PushTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.source = root / "source"
        self.remote = root / "remote.git"
        self.audit = root / "audit.jsonl"
        git(root, "init", "-b", "feat/ui", str(self.source))
        git(root, "init", "--bare", str(self.remote))
        self.sha = self.make_root("first")

    def make_root(self, message):
        tree = git(self.source, "mktree", data=b"").decode().strip()
        sha = git(self.source, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                  "commit-tree", tree, "-m", message).decode().strip()
        git(self.source, "update-ref", "refs/heads/feat/ui", sha)
        return sha

    def push(self, dry_run=False):
        def podman(command):
            self.assertEqual(command, [m3pod.podman_bin(), "exec", m3pod.container_name("worker"),
                                       "git", "-C", "/workspace/repo", "bundle", "create", "-", "feat/ui"])
            return git(self.source, "bundle", "create", "-", "feat/ui")

        with patch.object(broker, "_podman_output", side_effect=podman):
            return broker.broker_push("worker", "feat/ui", str(self.remote),
                                      dry_run=dry_run, audit_path=self.audit)

    def test_dry_run(self):
        result = self.push(True)
        self.assertEqual(result["commit"], self.sha)
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(git(self.remote, "for-each-ref"), b"")
        self.assertEqual(broker.read_audit_log(audit_path=self.audit), [result])

    def test_push_and_reject_non_fast_forward(self):
        result = self.push()
        self.assertEqual(result["status"], "pushed")
        self.assertEqual(result["commit"], self.sha)
        self.make_root("unrelated")
        with self.assertRaises(RuntimeError):
            self.push()
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/feat/ui").decode().strip(), self.sha)
        rows = broker.read_audit_log(audit_path=self.audit)
        self.assertEqual([r["status"] for r in rows], ["pushed", "failed"])
