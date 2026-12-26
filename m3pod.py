#!/usr/bin/env python3
"""m3pod: Disposable per-thread Podman worker CLI for AI coding agents (M3 Code friendly)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

VERSION = "0.5.1"
DEFAULT_IMAGE = "m3pod-worker:latest"
CONTAINER_PREFIX = "m3pod-worker-"
VOLUME_PREFIX = "m3pod-ws-"
LABEL_MANAGED = "m3pod.managed=true"
NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
CP_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def repo_root() -> Path:
    return Path(__file__).resolve().parent


def state_dir() -> Path:
    env_dir = os.environ.get("M3POD_HOME")
    if env_dir:
        return Path(env_dir).expanduser()
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            return Path(local_app) / "m3pod"
    return Path.home() / ".local" / "share" / "m3pod"


def checkpoints_dir(worker_name: str) -> Path:
    return state_dir() / "checkpoints" / worker_name


def validate_worker_name(name: str) -> str:
    if not NAME_PATTERN.match(name):
        raise ValueError(
            f"Invalid worker name '{name}'. Use 1-48 chars of lowercase a-z, 0-9, '-', '_' starting with a-z/0-9."
        )
    return name


def validate_checkpoint_name(name: str) -> str:
    if not CP_PATTERN.match(name):
        raise ValueError(
            f"Invalid checkpoint name '{name}'. Use 1-64 chars of A-Z, a-z, 0-9, '.', '-', '_'."
        )
    return name


def container_name(worker_name: str) -> str:
    return f"{CONTAINER_PREFIX}{worker_name}"


def volume_name(worker_name: str) -> str:
    return f"{VOLUME_PREFIX}{worker_name}"


def podman_bin() -> str:
    return os.environ.get("M3POD_PODMAN_BIN", "podman")


def run_cmd(
    cmd: list[str],
    *,
    capture: bool = False,
    check: bool = True,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        cmd,
        capture_output=capture,
        check=check,
        input=input_bytes,
    )


def build_create_command(
    worker_name: str,
    *,
    image: str = DEFAULT_IMAGE,
    cpus: str = "2",
    memory: str = "4g",
    pids_limit: int = 512,
    shm_size: str = "1g",
    tmp_size: str = "1g",
    novnc_port: int | None = None,
    auto_display: bool = False,
    vnc_password: str | None = None,
    env_vars: list[str] | None = None,
    preview_ports: list[int] | None = None,
) -> list[str]:
    """Build a rootless, isolated `podman run` command for a worker."""
    validate_worker_name(worker_name)
    cname = container_name(worker_name)
    vname = volume_name(worker_name)

    port_spec = f"127.0.0.1:{novnc_port}:6080" if novnc_port else "127.0.0.1::6080"

    cmd = [
        podman_bin(),
        "run",
        "-d",
        "--name",
        cname,
        "--hostname",
        f"m3pod-{worker_name}",
        "--label",
        LABEL_MANAGED,
        "--label",
        f"m3pod.worker={worker_name}",
        "--label",
        f"m3pod.image={image}",
        "--cpus",
        str(cpus),
        "--memory",
        str(memory),
        "--pids-limit",
        str(pids_limit),
        "--shm-size",
        str(shm_size),
        "--tmpfs",
        f"/tmp:rw,size={tmp_size}",
        "--security-opt",
        "no-new-privileges:true",
        "-p",
        port_spec,
        "-v",
        f"{vname}:/workspace",
        "-e",
        f"M3POD_AUTO_DISPLAY={'1' if auto_display else '0'}",
    ]

    for port in preview_ports or []:
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Preview port must be an integer between 1 and 65535")
        cmd.extend(["-p", f"127.0.0.1::{port}"])

    if vnc_password:
        cmd.extend(["-e", f"M3POD_VNC_PASSWORD={vnc_password}"])

    for item in env_vars or []:
        cmd.extend(["-e", item])

    cmd.append(image)
    return cmd


def get_novnc_host_port(worker_name: str) -> str | None:
    return get_host_port(worker_name, 6080)


def get_host_port(worker_name: str, container_port: int) -> str | None:
    cname = container_name(worker_name)
    res = run_cmd([podman_bin(), "port", cname, f"{container_port}/tcp"], capture=True, check=False)
    if res.returncode != 0:
        return None
    out = res.stdout.decode("utf-8", errors="replace").strip()
    if not out:
        return None
    # Format: "127.0.0.1:41234"
    first_line = out.splitlines()[0].strip()
    if ":" in first_line:
        return first_line.rsplit(":", 1)[-1]
    return None


def cmd_doctor(_args: argparse.Namespace) -> int:
    print(f"m3pod doctor (OS: {platform.system()} {platform.release()}, Arch: {platform.machine()})")
    pbin = podman_bin()
    resolved = shutil.which(pbin)
    if not resolved:
        print(f"[NG] podman not found in PATH (looked for '{pbin}').")
        print("     Linux/WSL2: sudo apt install podman")
        print("     Windows:    winget install RedHat.Podman  (or install Podman Desktop)")
        return 1
    print(f"[OK] podman binary: {resolved}")

    ver = run_cmd([pbin, "--version"], capture=True, check=False)
    if ver.returncode == 0:
        print(f"[OK] {ver.stdout.decode('utf-8', errors='replace').strip()}")
    else:
        print("[NG] podman --version failed.")
        return 1

    info = run_cmd([pbin, "info", "--format", "json"], capture=True, check=False)
    if info.returncode != 0:
        err = info.stderr.decode("utf-8", errors="replace").strip()
        print(f"[NG] podman daemon/machine is not reachable: {err}")
        if platform.system() in ("Windows", "Darwin"):
            print("     Hint: run `podman machine init --memory 8192 --cpus 4 && podman machine start`")
        return 1

    try:
        info_json = json.loads(info.stdout.decode("utf-8", errors="replace"))
        host = info_json.get("host", {})
        mem_total = host.get("memTotal", 0)
        mem_gb = mem_total / (1024**3) if mem_total else 0
        arch = host.get("arch", "unknown")
        rootless = host.get("security", {}).get("rootless", None)
        print(f"[OK] podman engine ready (arch={arch}, rootless={rootless}, mem={mem_gb:.1f} GiB)")
        if mem_gb and mem_gb < 6.0:
            print("[WARN] Engine memory is under 6 GiB; 8 GiB+ is recommended for parallel workers + Chromium.")
    except json.JSONDecodeError:
        print("[OK] podman engine ready")

    img = run_cmd([pbin, "image", "exists", DEFAULT_IMAGE], capture=True, check=False)
    if img.returncode == 0:
        print(f"[OK] default worker image present: {DEFAULT_IMAGE}")
    else:
        print(f"[INFO] worker image '{DEFAULT_IMAGE}' not built yet. Run: m3pod build")

    if platform.system() == "Linux":
        watches_path = Path("/proc/sys/fs/inotify/max_user_watches")
        if watches_path.exists():
            watches = watches_path.read_text(encoding="utf-8").strip()
            print(f"[INFO] fs.inotify.max_user_watches = {watches}")

    return 0


def cmd_stats(_args: argparse.Namespace) -> int:
    podman = podman_bin()
    result = run_cmd([podman, "ps", "--filter", f"label={LABEL_MANAGED}",
                      "--format", "{{.Names}}"], capture=True, check=False)
    if result.returncode:
        print(result.stderr.decode(errors="replace").strip(), file=sys.stderr)
        return result.returncode
    names = result.stdout.decode().split()
    if not names:
        print("No running m3pod workers.")
        return 0
    return run_cmd([podman, "stats", "--no-stream", *names], check=False).returncode


def cmd_info(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    result = run_cmd([podman_bin(), "container", "inspect", container_name(name)],
                     capture=True, check=False)
    if result.returncode:
        print(result.stderr.decode(errors="replace").strip(), file=sys.stderr)
        return result.returncode
    worker = json.loads(result.stdout)[0]
    volume = next((mount.get("Name") or mount.get("Source")
                   for mount in worker.get("Mounts", []) if mount["Destination"] == "/workspace"), None)
    count = sum(path.is_file() for path in checkpoints_dir(name).glob("*.tar.gz"))
    print(f"Worker: {name}")
    print(f"Status: {worker['State']['Status']}")
    print(f"Image: {worker.get('ImageName') or worker.get('Image', '-')}")
    print(f"Workspace volume: {volume or '-'}")
    print(f"noVNC port: {get_novnc_host_port(name) or '-'}")
    print(f"Checkpoints: {count}")
    return 0


def cmd_prune(_args: argparse.Namespace) -> int:
    podman = podman_bin()
    containers = run_cmd([podman, "container", "prune", "--force", "--filter",
                          f"label={LABEL_MANAGED}"], check=False)
    images = run_cmd([podman, "image", "prune", "--force"], check=False)
    usage = run_cmd([podman, "system", "df"], check=False)
    return containers.returncode or images.returncode or usage.returncode


def build_image_command(args: argparse.Namespace) -> list[str]:
    root = repo_root()
    cfile = root / "Containerfile"
    cmd = [
        podman_bin(),
        "build",
        "-f",
        str(cfile),
        "-t",
        args.tag,
        "--build-arg",
        f"BASE_IMAGE={args.base_image}",
    ]
    if args.platform:
        cmd.extend(["--platform", args.platform])
    for enabled, key in (
        (args.playwright, "INSTALL_PLAYWRIGHT"),
        (args.agents, "INSTALL_AGENTS"),
        (args.cjk_fonts, "ENABLE_CJK_FONTS"),
    ):
        if enabled:
            cmd.extend(["--build-arg", f"{key}=1"])
    cmd.append(str(root))
    return cmd


def cmd_build(args: argparse.Namespace) -> int:
    root = repo_root()
    cfile = root / "Containerfile"
    if not cfile.exists():
        print(f"Containerfile not found at {cfile}", file=sys.stderr)
        return 1

    cmd = build_image_command(args)
    print("Running:", " ".join(cmd))
    res = run_cmd(cmd, check=False)
    return res.returncode


def cmd_create(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    vname = volume_name(name)

    cmd = build_create_command(
        name,
        image=args.image,
        cpus=args.cpus,
        memory=args.memory,
        pids_limit=args.pids_limit,
        shm_size=args.shm_size,
        tmp_size=args.tmp_size,
        novnc_port=args.port,
        auto_display=args.display,
        vnc_password=args.vnc_password,
        env_vars=args.env,
        preview_ports=args.preview_port,
    )
    run_cmd([podman_bin(), "volume", "create", vname], capture=True, check=False)
    res = run_cmd(cmd, check=False)
    if res.returncode != 0:
        return res.returncode

    if args.repo:
        branch_part = f"-b {shlex.quote(args.branch)} " if args.branch else ""
        clone_cmd = f"git clone {branch_part}{shlex.quote(args.repo)} /workspace/repo"
        print(f"Cloning {args.repo} into /workspace/repo ...")
        clone_res = run_cmd(
            [podman_bin(), "exec", container_name(name), "bash", "-lc", clone_cmd],
            check=False,
        )
        if clone_res.returncode != 0:
            print("[WARN] git clone failed; worker container is still running.", file=sys.stderr)

    host_port = get_novnc_host_port(name)
    print(f"Created worker '{name}' (container: {container_name(name)}, volume: {vname})")
    if host_port:
        print(f"  noVNC local endpoint (after `m3pod display start {name}`): http://127.0.0.1:{host_port}/vnc.html")
    for port in args.preview_port:
        mapped = get_host_port(name, port)
        if mapped:
            print(f"  Preview ({port}/tcp): http://127.0.0.1:{mapped}")
    return 0


def cmd_ls(_args: argparse.Namespace) -> int:
    res = run_cmd(
        [
            podman_bin(),
            "ps",
            "-a",
            "--filter",
            f"label={LABEL_MANAGED}",
            "--format",
            "table {{.Names}}\t{{.Status}}\t{{.Ports}}\t{{.Image}}",
        ],
        check=False,
    )
    return res.returncode


def cmd_exec(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("No command specified. Example: m3pod exec myworker -- ls -la", file=sys.stderr)
        return 2

    cmd = [podman_bin(), "exec"]
    if args.interactive or (sys.stdin.isatty() and sys.stdout.isatty()):
        cmd.append("-it")
    cmd.append(container_name(name))
    cmd.extend(command)
    return run_cmd(cmd, check=False).returncode


def cmd_shell(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    return run_cmd([podman_bin(), "exec", "-it", container_name(name), "bash", "-l"], check=False).returncode


def cmd_display(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cname = container_name(name)
    if args.action == "start":
        res = run_cmd([podman_bin(), "exec", cname, "/opt/m3pod/display-start.sh"], check=False)
        if res.returncode != 0:
            return res.returncode
        port = get_novnc_host_port(name)
        if port:
            print(f"Local noVNC URL : http://127.0.0.1:{port}/vnc.html")
            print(f"Tailscale Serve : tailscale serve --bg http://127.0.0.1:{port}")
        return 0
    if args.action == "stop":
        stop_args = ["--viewer-only"] if args.viewer_only else []
        return run_cmd(
            [podman_bin(), "exec", cname, "/opt/m3pod/display-stop.sh", *stop_args],
            check=False,
        ).returncode
    if args.action == "status":
        port = get_novnc_host_port(name)
        res = run_cmd(
            [podman_bin(), "exec", cname, "bash", "-lc", "ls -1 /tmp/m3pod-run/*.pid 2>/dev/null || true"],
            capture=True,
            check=False,
        )
        pids = res.stdout.decode("utf-8", errors="replace").strip().splitlines()
        state = "running" if pids else "stopped"
        print(f"Worker '{name}' display: {state}")
        if port:
            print(f"Local noVNC URL : http://127.0.0.1:{port}/vnc.html")
        return 0
    return 2


def cmd_checkpoint(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cp_name = (
        validate_checkpoint_name(args.cp_name)
        if args.cp_name
        else dt.datetime.now(dt.timezone.utc).strftime("cp-%Y%m%d-%H%M%S")
    )
    out_dir = checkpoints_dir(name)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{cp_name}.tar.gz"

    res = run_cmd(
        [podman_bin(), "exec", container_name(name), "tar", "-C", "/workspace", "-czf", "-", "."],
        capture=True,
        check=False,
    )
    if res.returncode != 0:
        print(res.stderr.decode("utf-8", errors="replace"), file=sys.stderr)
        return res.returncode

    archive_path.write_bytes(res.stdout)
    size_kb = archive_path.stat().st_size / 1024
    print(f"Saved checkpoint '{cp_name}' -> {archive_path} ({size_kb:.1f} KiB)")
    return 0


def cmd_checkpoints(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    out_dir = checkpoints_dir(name)
    if not out_dir.exists():
        print(f"No checkpoints found for '{name}'.")
        return 0
    files = sorted(out_dir.glob("*.tar.gz"))
    if not files:
        print(f"No checkpoints found for '{name}'.")
        return 0
    for f in files:
        cp_name = f.name[: -len(".tar.gz")]
        size_kb = f.stat().st_size / 1024
        print(f"- {cp_name} ({size_kb:.1f} KiB)")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cp_name = validate_checkpoint_name(args.checkpoint)
    archive_path = checkpoints_dir(name) / f"{cp_name}.tar.gz"
    if not archive_path.exists():
        print(f"Checkpoint not found: {archive_path}", file=sys.stderr)
        return 1

    data = archive_path.read_bytes()
    restore_sh = "find /workspace -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar -C /workspace -xzf -"
    res = run_cmd(
        [podman_bin(), "exec", "-i", container_name(name), "bash", "-lc", restore_sh],
        capture=True,
        check=False,
        input_bytes=data,
    )
    if res.returncode != 0:
        print(res.stderr.decode("utf-8", errors="replace"), file=sys.stderr)
        return res.returncode

    print(f"Restored worker '{name}' /workspace from checkpoint '{cp_name}'.")
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cname = container_name(name)
    print(f"Resetting OS container '{cname}' while preserving volume '{volume_name(name)}' ...")
    run_cmd([podman_bin(), "rm", "-f", cname], check=False)

    cmd = build_create_command(
        name,
        image=args.image,
        cpus=args.cpus,
        memory=args.memory,
        pids_limit=args.pids_limit,
        shm_size=args.shm_size,
        tmp_size=args.tmp_size,
        novnc_port=args.port,
        auto_display=args.display,
    )
    res = run_cmd(cmd, check=False)
    if res.returncode == 0:
        print(f"Reset complete for '{name}'. /workspace volume preserved.")
    return res.returncode


def cmd_logs(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cmd = [podman_bin(), "logs"]
    if args.follow:
        cmd.append("-f")
    cmd.extend(["--tail", str(args.tail), container_name(name)])
    return run_cmd(cmd, check=False).returncode


def cmd_destroy(args: argparse.Namespace) -> int:
    name = validate_worker_name(args.name)
    cname = container_name(name)
    vname = volume_name(name)
    res = run_cmd([podman_bin(), "rm", "-f", cname], check=False)
    if args.purge_volume:
        run_cmd([podman_bin(), "volume", "rm", "-f", vname], check=False)
        print(f"Destroyed worker '{name}' and purged volume '{vname}'. (Checkpoints preserved)")
    else:
        print(f"Destroyed worker container '{cname}'. (Volume '{vname}' and checkpoints preserved)")
    return res.returncode


def cmd_git_push(args: argparse.Namespace) -> int:
    try:
        import git_broker

        result = git_broker.broker_push(
            args.name, args.branch, args.remote, repo_dir=args.repo_dir,
            allowed_prefixes=tuple(args.allow_prefix) if args.allow_prefix else git_broker.DEFAULT_ALLOWED_PREFIXES,
            allowed_repos=args.allow_repo, dry_run=args.dry_run)
    except ImportError as exc:
        print(f"Git broker unavailable: {exc}", file=sys.stderr)
        return 1
    except git_broker.PolicyError as exc:
        print(f"Push denied: {exc}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Push failed: {exc}", file=sys.stderr)
        return 1

    if result["status"] not in ("pushed", "dry_run"):
        reason = result.get("error") or result.get("reason") or result["status"]
        print(f"Push failed: {reason}", file=sys.stderr)
        return 1
    print(f"status={result['status']} branch={result['branch']} "
          f"commit={result['commit']} remote={result['remote']}")
    return 0


def cmd_git_audit(args: argparse.Namespace) -> int:
    try:
        import git_broker

        entries = git_broker.read_audit_log(limit=args.limit)
    except (ImportError, OSError, RuntimeError) as exc:
        print(f"Cannot read Git audit log: {exc}", file=sys.stderr)
        return 1
    if not entries:
        print("No audit entries.")
    for entry in entries:
        print(" ".join(f"{key}={value}" for key, value in entry.items()).replace("\n", " ").replace("\r", " "))
    return 0


def cmd_router(args: argparse.Namespace) -> int:
    import router

    router.run_router(port=args.port, token=args.token, require_auth=not args.no_auth)
    return 0


def cmd_thread(args: argparse.Namespace) -> int:
    import thread_bridge

    if args.action == "exec":
        if not args.command:
            raise ValueError("Expected a command after --")
        code, stdout, stderr = thread_bridge.exec_in_thread(args.thread_id, args.command)
        sys.stdout.write(stdout)
        sys.stderr.write(stderr)
        return code
    if args.action == "attach":
        result = thread_bridge.attach_thread(
            args.thread_id, image=args.image, repo=args.repo, branch=args.branch,
            preview_ports=args.preview_port, display=args.display,
        )
    elif args.action == "ls":
        result = thread_bridge.list_threads()
    else:
        result = thread_bridge.detach_thread(args.thread_id, purge_volume=args.purge_volume)

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        for row in result if isinstance(result, list) else [result]:
            print("  ".join(f"{key}={value}" for key, value in row.items()))
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    import mcp_server

    if args.http:
        mcp_server.serve_http(port=args.port, token=args.token, require_auth=not args.no_auth)
    else:
        mcp_server.serve_stdio()
    return 0


def add_preview_port(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--preview-port", type=int, action="append", default=[],
                        help="Publish a container TCP port on loopback (repeatable)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="m3pod",
        description="Disposable per-thread Podman worker CLI for AI coding agents.",
    )
    parser.add_argument("--version", "-V", action="version", version=f"%(prog)s {VERSION}")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    mcp = sub.add_parser("mcp", help="Serve MCP over stdio or Streamable HTTP")
    mcp.add_argument("--http", action="store_true", help="Listen on 127.0.0.1")
    mcp.add_argument("--port", type=int, default=18444)
    mcp.add_argument("--token", help="HTTP bearer token (generated by default)")
    mcp.add_argument("--no-auth", action="store_true", help="Disable HTTP bearer authentication")
    mcp.set_defaults(func=cmd_mcp)
    thread = sub.add_parser("thread", help="Manage per-thread workers")
    thread.set_defaults(func=cmd_thread, json=False)
    actions = thread.add_subparsers(dest="action", required=True)
    attach = actions.add_parser("attach", help="Create or reuse a thread worker")
    attach.add_argument("thread_id")
    attach.add_argument("--image", default=DEFAULT_IMAGE)
    attach.add_argument("--repo")
    attach.add_argument("--branch")
    add_preview_port(attach)
    attach.add_argument("--display", action="store_true")
    attach.add_argument("--json", action="store_true")
    execute = actions.add_parser("exec", help="Run a command in the thread worker")
    execute.add_argument("thread_id")
    execute.add_argument("command", nargs=argparse.REMAINDER)
    listing = actions.add_parser("ls", help="List attached threads")
    listing.add_argument("--json", action="store_true")
    detach = actions.add_parser("detach", help="Remove a thread worker")
    detach.add_argument("thread_id")
    detach.add_argument("--purge-volume", action="store_true")

    p_router = sub.add_parser("router", help="Start the m3pod router")
    p_router.add_argument("--port", type=int, default=18443, help="Listen port (default: 18443)")
    p_router.add_argument("--token", help="Authentication token")
    p_router.add_argument("--no-auth", action="store_true", help="Disable authentication")
    p_router.set_defaults(func=cmd_router)

    p_doc = sub.add_parser("doctor", help="Check Podman engine and host readiness")
    p_doc.set_defaults(func=cmd_doctor)

    p_build = sub.add_parser("build", help="Build the m3pod worker OCI image")
    p_build.add_argument("--tag", default=DEFAULT_IMAGE, help=f"Image tag (default: {DEFAULT_IMAGE})")
    p_build.add_argument("--base-image", default="ubuntu:24.04", help="Base Ubuntu image (default: ubuntu:24.04)")
    p_build.add_argument("--platform", default=None, help="Target platform, e.g. linux/amd64 or linux/arm64")
    p_build.add_argument("--playwright", action="store_true", help="Install Playwright")
    p_build.add_argument("--agents", action="store_true", help="Install coding agents")
    p_build.add_argument("--cjk-fonts", action="store_true", help="Enable CJK fonts")
    p_build.set_defaults(func=cmd_build)

    sub.add_parser("stats", help="Show running workers' CPU, memory and PIDs").set_defaults(func=cmd_stats)
    p_info = sub.add_parser("info", help="Show worker details and checkpoint count")
    p_info.add_argument("name")
    p_info.set_defaults(func=cmd_info)
    sub.add_parser("prune", help="Remove stopped managed containers and all dangling images").set_defaults(func=cmd_prune)

    p_create = sub.add_parser("create", help="Create a new isolated worker container")
    p_create.add_argument("name", help="Worker name (a-z, 0-9, '-', '_')")
    p_create.add_argument("--image", default=DEFAULT_IMAGE)
    p_create.add_argument("--repo", default=None, help="Optional git URL to clone into /workspace/repo")
    p_create.add_argument("--branch", default=None, help="Optional git branch to checkout on clone")
    p_create.add_argument("--cpus", default="2")
    p_create.add_argument("--memory", default="4g")
    p_create.add_argument("--pids-limit", type=int, default=512)
    p_create.add_argument("--shm-size", default="1g")
    p_create.add_argument("--tmp-size", default="1g")
    p_create.add_argument("--port", type=int, default=None, help="Fixed 127.0.0.1 host port for noVNC")
    p_create.add_argument("--display", action="store_true", help="Start virtual display automatically")
    p_create.add_argument("--vnc-password", default=None, help="Optional VNC password")
    p_create.add_argument("-e", "--env", action="append", default=[], help="Extra KEY=VALUE env var")
    add_preview_port(p_create)
    p_create.set_defaults(func=cmd_create)

    p_ls = sub.add_parser("ls", help="List m3pod workers")
    p_ls.set_defaults(func=cmd_ls)

    p_exec = sub.add_parser("exec", help="Execute a command inside a worker")
    p_exec.add_argument("name")
    p_exec.add_argument("-it", "--interactive", action="store_true")
    p_exec.add_argument("command", nargs=argparse.REMAINDER)
    p_exec.set_defaults(func=cmd_exec)

    p_shell = sub.add_parser("shell", help="Open an interactive bash shell in a worker")
    p_shell.add_argument("name")
    p_shell.set_defaults(func=cmd_shell)

    p_disp = sub.add_parser("display", help="Control per-worker virtual display (Xvfb + noVNC)")
    p_disp.add_argument("action", choices=["start", "stop", "status"])
    p_disp.add_argument("name")
    p_disp.add_argument("--viewer-only", action="store_true", help="On stop, keep Xvfb/Openbox running")
    p_disp.set_defaults(func=cmd_display)

    p_cp = sub.add_parser("checkpoint", help="Save a tar.gz checkpoint of /workspace")
    p_cp.add_argument("name")
    p_cp.add_argument("--name", dest="cp_name", default=None, help="Checkpoint label")
    p_cp.set_defaults(func=cmd_checkpoint)

    p_cps = sub.add_parser("checkpoints", help="List saved checkpoints for a worker")
    p_cps.add_argument("name")
    p_cps.set_defaults(func=cmd_checkpoints)

    p_rest = sub.add_parser("restore", help="Restore /workspace from a saved checkpoint")
    p_rest.add_argument("name")
    p_rest.add_argument("checkpoint")
    p_rest.set_defaults(func=cmd_restore)

    p_reset = sub.add_parser("reset", help="Recreate OS container while preserving /workspace")
    p_reset.add_argument("name")
    p_reset.add_argument("--image", default=DEFAULT_IMAGE)
    p_reset.add_argument("--cpus", default="2")
    p_reset.add_argument("--memory", default="4g")
    p_reset.add_argument("--pids-limit", type=int, default=512)
    p_reset.add_argument("--shm-size", default="1g")
    p_reset.add_argument("--tmp-size", default="1g")
    p_reset.add_argument("--port", type=int, default=None)
    p_reset.add_argument("--display", action="store_true")
    p_reset.set_defaults(func=cmd_reset)

    p_logs = sub.add_parser("logs", help="Show worker container logs")
    p_logs.add_argument("name")
    p_logs.add_argument("-f", "--follow", action="store_true")
    p_logs.add_argument("--tail", type=int, default=100)
    p_logs.set_defaults(func=cmd_logs)

    p_rm = sub.add_parser("destroy", help="Remove a worker container")
    p_rm.add_argument("name")
    p_rm.add_argument("--purge-volume", action="store_true", help="Also delete the /workspace volume")
    p_rm.set_defaults(func=cmd_destroy)

    p_git = sub.add_parser("git", help="Push worker branches and inspect the audit log")
    git_sub = p_git.add_subparsers(dest="git_command", required=True)
    push = git_sub.add_parser("push", help="Push a worker branch through the host Git broker")
    push.add_argument("name")
    push.add_argument("--branch", required=True)
    push.add_argument("--remote", required=True, metavar="URL")
    push.add_argument("--repo-dir", default="/workspace/repo")
    push.add_argument("--allow-prefix", action="append", metavar="PREFIX",
                      help="Override allowed branch prefixes (repeatable)")
    push.add_argument("--allow-repo", action="append", metavar="URL",
                      help="Restrict pushes to these repositories (repeatable)")
    push.add_argument("--dry-run", action="store_true", help="Check the commit without pushing")
    push.set_defaults(func=cmd_git_push)

    audit = git_sub.add_parser("audit", help="Show recent Git broker activity")
    audit.add_argument("--limit", type=int, default=20)
    audit.set_defaults(func=cmd_git_audit)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
