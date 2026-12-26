"""Persist M3 Code thread bindings and manage their Podman workers."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import m3pod


def worker_name_for_thread(thread_id: str) -> str:
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string")
    slug = re.sub("[^a-z0-9]+", "-", thread_id.lower())[:37].strip("-") or "thread"
    digest = hashlib.sha256(thread_id.encode()).hexdigest()[:8]
    return m3pod.validate_worker_name(f"t-{slug}-{digest}")


def load_registry() -> dict:
    try:
        data = json.loads((m3pod.state_dir() / "threads.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Invalid thread registry")
    return data


def save_registry(registry: dict) -> None:
    root = m3pod.state_dir()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        path.write_text(json.dumps(registry, indent=2), encoding="utf-8")
        os.replace(path, root / "threads.json")
    finally:
        path.unlink(missing_ok=True)


def _podman(*args, check=True):
    return m3pod.run_cmd([m3pod.podman_bin(), *args], capture=True, check=check)


def attach_thread(thread_id, *, image=m3pod.DEFAULT_IMAGE, repo=None, branch=None,
                  preview_ports=None, display=False) -> dict:
    worker = worker_name_for_thread(thread_id)
    container = m3pod.container_name(worker)
    registry = load_registry()
    if any(k != thread_id and v["worker"] == worker for k, v in registry.items()):
        raise ValueError("Worker name collision")
    previous = registry.get(thread_id, {}).get("preview_urls", {})
    ports = list(map(int, previous)) if preview_ports is None else preview_ports
    if not isinstance(ports, list) or any(
        type(p) is not int or not 1 <= p <= 65535 or p == 6080 for p in ports
    ):
        raise ValueError("Expected TCP preview ports from 1 to 65535 excluding 6080")
    ports = list(dict.fromkeys(ports))
    state = _podman("inspect", "--format", "{{.State.Running}}", container, check=False)
    if state.returncode:
        cmd = m3pod.build_create_command(worker, image=image, auto_display=display, preview_ports=ports)
        _podman("volume", "create", "--ignore", m3pod.volume_name(worker))
        m3pod.run_cmd(cmd, capture=True)
        status = "created"
    elif state.stdout.strip().lower() in (b"true", b"running"):
        status = "reused"
    else:
        _podman("start", container)
        status = "started"

    novnc = m3pod.get_novnc_host_port(worker)
    urls = {}
    for port in dict.fromkeys([*map(int, previous), *ports] if status != "created" else ports):
        result = _podman("port", container, f"{port}/tcp")
        host = result.stdout.decode().strip().splitlines()[0].rsplit(":", 1)[-1]
        urls[str(port)] = f"http://127.0.0.1:{int(host)}"
    entry = dict(thread_id=thread_id, worker=worker, status=status,
                 novnc_url=f"http://127.0.0.1:{novnc}/vnc.html" if novnc else None,
                 preview_urls=urls)
    registry[thread_id] = entry
    save_registry(registry)
    if repo and status == "created":
        options = ["--branch", branch] if branch else []
        _podman("exec", container, "git", "clone", *options, "--", repo, "/workspace/repo")
    return entry


def _bound_worker(registry, thread_id):
    worker = worker_name_for_thread(thread_id)
    if registry.get(thread_id, {}).get("worker") != worker:
        raise ValueError("Thread is not attached")
    return worker


def exec_in_thread(thread_id, command: list[str]) -> tuple[int, str, str]:
    worker = _bound_worker(load_registry(), thread_id)
    if not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command):
        raise ValueError("command must be a non-empty string array")
    result = _podman("exec", m3pod.container_name(worker), *command, check=False)
    return (result.returncode, result.stdout.decode(errors="replace"),
            result.stderr.decode(errors="replace"))


def list_threads() -> list[dict]:
    return list(load_registry().values())


def detach_thread(thread_id, *, purge_volume=False) -> dict:
    registry = load_registry()
    worker = _bound_worker(registry, thread_id)
    _podman("rm", "--ignore", "-f", m3pod.container_name(worker))
    if purge_volume:
        _podman("volume", "rm", "--ignore", m3pod.volume_name(worker))
    del registry[thread_id]
    save_registry(registry)
    return dict(thread_id=thread_id, worker=worker, status="detached")
