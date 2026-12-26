"""Export a worker branch as a bundle and push it using host credentials only."""

import json
import os
import re
import subprocess
import tempfile
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import m3pod

DEFAULT_ALLOWED_PREFIXES = ("m3pod/", "feat/", "fix/", "agent/")
PROTECTED_BRANCHES = ("main", "master")


class PolicyError(ValueError):
    """The requested destination or branch is outside the broker policy."""


def validate_push_policy(branch, remote_url, *, allowed_prefixes=DEFAULT_ALLOWED_PREFIXES,
                         allowed_repos=None):
    if (not branch or branch.startswith(("+", "-", "release/"))
            or branch in PROTECTED_BRANCHES or branch.endswith(".")
            or ".." in branch or "@{" in branch
            or any(c.isspace() or not c.isprintable() or c in "~^:?*[\\" for c in branch)
            or any(not part or part.startswith(".") or part.endswith(".lock")
                   for part in branch.split("/"))
            or not any(prefix and branch.startswith(prefix) for prefix in allowed_prefixes)):
        raise PolicyError("Branch is not permitted")
    if (not remote_url or remote_url.startswith("-") or "::" in remote_url.split("/", 1)[0]
            or any(not c.isprintable() for c in remote_url)
            or (allowed_repos is not None and remote_url not in allowed_repos)):
        raise PolicyError("Remote is not permitted")


def sanitize_url(url):
    url = re.sub(r"(://)[^/?#\s]*@", r"\1***@", url)
    url = re.sub(r"^[^/@\s]+:[^/@\s]+@", "***@", url)
    return re.split(r"[?#]", url, maxsplit=1)[0]


def _audit_file(audit_path):
    if audit_path is not None:
        return Path(audit_path)
    return m3pod.state_dir() / "audit" / "git_broker.jsonl"


def append_audit_log(entry, audit_path=None):
    path = _audit_file(audit_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = dict(entry)
    for key in ("worker", "branch"):
        if key in row and "@" in row[key] and ":" in row[key]:
            row[key] = "[redacted]"
    if "remote" in row:
        row["remote"] = sanitize_url(row["remote"])
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row) + "\n")


def read_audit_log(limit=20, audit_path=None):
    if limit <= 0:
        return []
    try:
        with _audit_file(audit_path).open(encoding="utf-8") as stream:
            return [json.loads(line) for line in deque(stream, maxlen=limit)]
    except FileNotFoundError:
        return []


def _podman_output(command):
    return subprocess.run(command, check=True, capture_output=True, timeout=120).stdout


def broker_push(worker_name, branch, remote_url, *, repo_dir="/workspace/repo",
                allowed_prefixes=DEFAULT_ALLOWED_PREFIXES, allowed_repos=None,
                dry_run=False, audit_path=None):
    entry = dict(timestamp=datetime.now(timezone.utc).isoformat(), worker=worker_name,
                 branch=branch, remote=sanitize_url(remote_url), commit=None, status="denied")
    try:
        try:
            m3pod.validate_worker_name(worker_name)
        except ValueError:
            entry["worker"] = "[invalid]"
            raise PolicyError("Invalid worker name") from None
        validate_push_policy(branch, remote_url, allowed_prefixes=allowed_prefixes,
                             allowed_repos=allowed_repos)
        entry["status"] = "failed"
        bundle = _podman_output([m3pod.podman_bin(), "exec", m3pod.container_name(worker_name),
                                 "git", "-C", repo_dir, "bundle", "create", "-", branch])
        if not bundle.startswith((b"# v2 git bundle\n", b"# v3 git bundle\n")):
            raise RuntimeError("Worker returned an invalid Git bundle")

        # Ignore inherited repository selection while retaining host credential helpers.
        env = os.environ.copy()
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE"):
            env.pop(key, None)
        env.setdefault("GIT_ALLOW_PROTOCOL", "file:https:ssh:http:git")
        env["GIT_TERMINAL_PROMPT"] = "0"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "worker.bundle"
            path.write_bytes(bundle)
            bare = Path(tmp) / "broker.git"

            def git(*args):
                return subprocess.run(
                    ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=tmp,
                    env=env, capture_output=True, check=True, timeout=120,
                ).stdout

            git("init", "--bare", "--template=", str(bare))
            ref = "refs/heads/" + branch
            refspec = f"{ref}:{ref}"
            git("-C", str(bare), "fetch", "--no-tags", str(path), refspec)
            entry["commit"] = git("-C", str(bare), "rev-parse", "--verify",
                                  ref + "^{commit}").decode("ascii").strip()
            if dry_run:
                entry["status"] = "dry_run"
            else:
                git("-C", str(bare), "push", "--no-follow-tags", "--", remote_url, refspec)
                entry["status"] = "pushed"
    except (OSError, subprocess.SubprocessError):
        # Commands and stderr may contain credentials or untrusted worker output.
        raise RuntimeError("Git broker operation failed") from None
    finally:
        append_audit_log(entry, audit_path)
    return entry

