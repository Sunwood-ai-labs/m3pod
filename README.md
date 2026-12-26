![m3pod v1.0.0 Header](docs/assets/release-v1.0.0-header.png)

# m3pod

[![CI](https://github.com/Sunwood-ai-labs/m3pod/actions/workflows/ci.yml/badge.svg)](https://github.com/Sunwood-ai-labs/m3pod/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Sunwood-ai-labs/m3pod)](https://github.com/Sunwood-ai-labs/m3pod/releases/latest)
[![License MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](https://www.python.org/downloads/)

English | [日本語](README.ja.md)

**Give each M3 Code thread its own Linux workspace.** Run workers side by side with rootless Podman, open a desktop in your browser when you need it, and push commits using credentials that stay on the host.

For example, one thread can redesign a form while another updates the test suite. Each worker has its own `/workspace` volume. You can rebuild either container without losing its files or interrupting the other thread.

## How m3pod compares with t3os

| | t3os | m3pod |
|---|---|---|
| Setup | Install an OS on a dedicated machine | Run Podman on an existing Linux or WSL2 host |
| Environment | A host OS for agents | A container and workspace volume per thread |
| Desktop | A VNC session per thread | An on-demand noVNC desktop per worker |
| Recovery | Manage the host OS as a unit | Rebuild a single container or restore its workspace independently |

## Quick Start

Install Git, Python 3.10 or later, and Podman. The CLI uses only the Python standard library. The first image build requires internet access.

### Linux or WSL2

Run these commands in Bash. Check that `doctor` reports `rootless=True` before building.

```bash
git clone https://github.com/Sunwood-ai-labs/m3pod.git
cd m3pod
bash bin/m3pod doctor
bash bin/m3pod build
bash bin/m3pod create demo
bash bin/m3pod stats
bash bin/m3pod info demo
bash bin/m3pod exec demo -- id
bash bin/m3pod display start demo
```

Look for `agent` in the output of `id`. Open the URL printed by `display start` (`http://127.0.0.1:<port>/vnc.html`) to see the desktop.

### Windows PowerShell

The Windows launcher uses local Python when `podman` is on the Windows PATH. Otherwise, it checks the selected WSL2 distribution for Python and Podman and falls back to Windows Python if the distribution is unavailable.

This example assumes both tools are installed in WSL2 and Podman is absent from the Windows PATH. Replace `Ubuntu` with the distribution name from `wsl -l -v`.

```powershell
git clone https://github.com/Sunwood-ai-labs/m3pod.git
cd m3pod
$env:M3POD_WSL_DISTRO = "Ubuntu"
$env:M3POD_WSL_HOME = "/tmp/m3pod-demo"
.\bin\m3pod.cmd doctor
.\bin\m3pod.cmd build
.\bin\m3pod.cmd create demo
.\bin\m3pod.cmd stats
.\bin\m3pod.cmd info demo
.\bin\m3pod.cmd display start demo
```

The defaults are `M3POD_WSL_DISTRO=m3pod` and `M3POD_WSL_HOME=/mnt/g/m3pod/data`. The example uses temporary storage. Choose a persistent, writable directory to keep checkpoints.

On either platform, add any combination of `--playwright`, `--agents` (Claude Code and Codex CLI), and `--cjk-fonts` to the build command.

### Linux with Quadlet

On a Linux host with rootless Podman, Quadlet, and systemd user services, run the installer as your regular user from the repository root. Keep the checkout in place. The installer links the CLI and Quadlet template to files in this directory.

```bash
./install.sh
systemctl --user daemon-reload
systemctl --user enable --now m3pod-router m3pod-mcp
systemctl --user status m3pod-router m3pod-mcp
```

The router and MCP server run as user services. The installer also links `m3pod-worker@.container` under `~/.config/containers/systemd/`. Review the template's image tag before starting a worker through systemd.

To pin a CLI worker to a published release, pull its image from GitHub Container Registry (GHCR). Podman selects `linux/amd64` or `linux/arm64` for your host.

```bash
image=ghcr.io/sunwood-ai-labs/m3pod-worker:v1.0.0
podman pull "$image"
bash bin/m3pod create demo-v1 --image "$image"
```

To uninstall, run the following commands as the same user. Worker data stays in place.

```bash
systemctl --user disable --now m3pod-router m3pod-mcp
./uninstall.sh
systemctl --user daemon-reload
```

### Restore a workspace and rebuild a worker

**Restoring a checkpoint clears the current workspace first.** Save any changes you need before running `restore`. On Windows, substitute `.\bin\m3pod.cmd` for `bash bin/m3pod`.

```bash
bash bin/m3pod display stop demo
bash bin/m3pod exec demo -- touch /workspace/example.txt
bash bin/m3pod checkpoint demo --name before
bash bin/m3pod exec demo -- rm /workspace/example.txt
bash bin/m3pod restore demo before
bash bin/m3pod reset demo
bash bin/m3pod exec demo -- ls /workspace/example.txt
bash bin/m3pod destroy demo
```

The final `ls` should find the restored file after the container reset. By default, `destroy` keeps the workspace volume. Add `--purge-volume` to delete it.

**Cleanup affects other projects too.** `bash bin/m3pod prune` removes stopped m3pod workers and all dangling Podman images without prompting. Review `bash bin/m3pod ls` and `podman images --filter dangling=true` first.

## Tailscale Screen Router

Switch between worker desktops from a phone or computer on the same tailnet. After building the image, start two desktops and the router. Skip creation if the workers already exist.

```bash
bash bin/m3pod create feat-ui
bash bin/m3pod create test-api
bash bin/m3pod display start feat-ui
bash bin/m3pod display start test-api
bash bin/m3pod router --port 18443
```

Leave the router running. In a second terminal, check for existing HTTPS routes before assigning the port.

```bash
tailscale serve status
tailscale serve http://127.0.0.1:18443
```

1. Open the HTTPS URL printed by Serve with the router token appended, as in `https://<host>.<tailnet>.ts.net/?token=<TOKEN>`. Keep this URL private.
2. In the same browser, bookmark `/sessions/` without the token. Select `feat-ui` to open `/sessions/feat-ui/vnc.html`.
3. Return to the list to switch to `test-api`. When finished, press Ctrl+C in each terminal to stop Serve and the router.

Keep router authentication enabled and use Tailscale Serve only. Funnel would expose the endpoint publicly. The router token is separate from each worker's optional VNC password.

## Git Broker

Push a committed branch from a worker without copying SSH keys into it. This example assumes `feat/login` exists in `/workspace/repo` on `feat-ui`. Replace the example remote with a repository you can write to.

```bash
remote=git@github.com:example/app.git
bash bin/m3pod git push feat-ui --branch feat/login --remote "$remote"
bash bin/m3pod git audit --limit 10
```

The broker checks the branch, exports its commits with `git bundle`, and pushes from a temporary host repository to the same branch name. Uncommitted changes stay in the worker.

- Default branch prefixes are `m3pod/`, `feat/`, `fix/`, and `agent/`. Use `--allow-prefix` and `--allow-repo` to specify permitted prefixes and remote URLs.
- The broker rejects force pushes and pushes to `main`, `master`, and `release/*`. These rules apply only to pushes through the broker.
- `git audit` shows the latest 20 entries by default from `audit/git_broker.jsonl` in the host state directory.

## M3 Code Thread Bridge & MCP

The examples below assume `m3pod` is on your PATH. Replace `thread-01` with your M3 Code thread ID.

```bash
m3pod thread attach thread-01 --preview-port 3000
m3pod thread exec thread-01 -- pwd
```

Start your development server inside the worker on `0.0.0.0:3000`. On the host, open the loopback URL returned by `attach`. The host port may differ from the worker port. When finished, run `m3pod thread detach thread-01` to remove the container and keep its workspace.

### Local MCP over stdio

Add this entry to your M3 Code MCP configuration. Use an absolute executable path if the client cannot find `m3pod`.

```json
{
  "mcpServers": {
    "m3pod": {
      "command": "m3pod",
      "args": ["mcp"]
    }
  }
}
```

### Remote MCP over Streamable HTTP

Start the server on the host. To supply your own bearer token, append `--token "$MCP_TOKEN"`.

```bash
m3pod mcp --http --port 18444
```

In another terminal, configure Tailscale Serve. If the screen router already uses the default HTTPS port, choose a separate HTTPS port for MCP.

```bash
tailscale serve --bg http://127.0.0.1:18444
```

Append `/mcp` to the HTTPS URL printed by Serve. Configure the client to send `Authorization: Bearer <token>` with requests to that endpoint. Check that the tool list includes `m3pod_thread_list`.

To install the optional [M3 Code and Codex skill](skills/m3pod/SKILL.md), copy the entire `skills/m3pod` directory into your client's skills directory.

## Security Boundaries

- Use rootless Podman and check its status with `doctor`. The default image runs as the unprivileged `agent` user with `no-new-privileges`.
- Workers have outbound network access. The default configuration leaves the host home directory, SSH keys, and Podman socket unmounted. Code inside a worker can read files in its workspace and any secrets you pass in.
- noVNC binds to `127.0.0.1`. Other users on a shared host may still be able to connect. Set a VNC password where appropriate.
- Checkpoints are `.tar.gz` archives that include uncommitted files. Restrict access to them and restore only trusted archives.
- Containers share the Linux kernel. Use a disposable VM for malware analysis.

## Command Reference

Run these commands after `bash bin/m3pod` or `.\bin\m3pod.cmd`. Append `--help` for options.

| Command | Purpose |
|---|---|
| `--version` | Print the CLI version |
| `doctor` | Check Podman connectivity, architecture, and rootless mode |
| `build [--playwright] [--agents] [--cjk-fonts]` | Build the worker image with optional tools and fonts |
| `create NAME [--repo URL] [--branch BRANCH]` | Create a worker and optionally clone a repository into `/workspace/repo` |
| `ls` | List workers |
| `stats` | Show CPU, memory, and process counts for running workers |
| `info NAME` | Inspect a worker |
| `prune` | Remove stopped workers and all dangling Podman images without prompting |
| `exec NAME -- COMMAND ...` | Run a command inside a worker |
| `shell NAME` | Open an interactive Bash shell |
| `display start NAME` / `display status NAME` / `display stop NAME` | Start, inspect, or stop a desktop |
| `router [--port PORT] [--token TOKEN]` | Start the screen router and session list on port 18443 by default |
| `thread attach ID [--preview-port PORT]` | Assign a worker and optionally forward a preview port |
| `thread exec ID -- COMMAND ...` | Run a command in the thread's worker |
| `thread ls` | List thread assignments |
| `thread detach ID` | Remove the container and keep the volume |
| `mcp` | Start the stdio server |
| `mcp --http --port 18444` | Serve Streamable HTTP at `/mcp` |
| `git push NAME --branch BRANCH --remote URL [--dry-run]` | Push a permitted branch from the host |
| `git audit [--limit N]` | Read the Git Broker audit log |
| `checkpoint NAME [--name LABEL]` | Archive the workspace on the host |
| `checkpoints NAME` | List saved checkpoints |
| `restore NAME LABEL` | Replace the workspace with a checkpoint |
| `reset NAME` | Recreate the container and retain its volume |
| `logs NAME [-f]` | Show or follow container logs |
| `destroy NAME [--purge-volume]` | Remove the container and optionally its volume |

## Repository Layout

| Path | Contents |
|---|---|
| `bin/`, `m3pod.py` | Platform launchers and CLI |
| `Containerfile`, `worker/` | Worker image and startup scripts |
| `router.py`, `git_broker.py` | Desktop routing and host-side Git operations |
| `thread_bridge.py`, `mcp_server.py`, `skills/m3pod/` | Thread assignments, MCP transports, and agent instructions |
| `install.sh`, `uninstall.sh`, `systemd/`, `quadlet/` | Linux installation and service definitions |
| `docs/assets/`, `scripts/render_header.ps1` | Release artwork and PNG renderer |
| `tests/` | Unit tests and end-to-end checks |

Run the unit tests without Podman from the repository root with `python3 -m unittest discover -s tests -v`.

## Documentation

- [Design and isolation](docs/DESIGN.md) · [Roadmap](docs/ROADMAP.md) · [Release plan](docs/RELEASE_PLAN.md)
- [v1.0.0 release notes](docs/RELEASE_NOTES_v1.0.0.md) · [Changelog](CHANGELOG.md)
- Earlier releases: [v0.5.1](docs/RELEASE_NOTES_v0.5.1.md) · [v0.5.0](docs/RELEASE_NOTES_v0.5.0.md) · [v0.4.0](docs/RELEASE_NOTES_v0.4.0.md) · [v0.3.0](docs/RELEASE_NOTES_v0.3.0.md) · [v0.2.0](docs/RELEASE_NOTES_v0.2.0.md) · [v0.1.0](docs/RELEASE_NOTES_v0.1.0.md)
- [Security policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
