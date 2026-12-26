# Changelog

Notable changes are recorded here in the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [Unreleased]

## [1.0.0] - 2026-12-26

### Added

- systemd user services that keep the router and MCP server running on Linux, plus a Quadlet definition for Podman.
- `install.sh` and `uninstall.sh`, which install and remove m3pod while keeping existing worker data.
- A workflow that publishes `linux/amd64` and `linux/arm64` worker images to GHCR.

## [0.5.1] - 2026-12-26

### Added

- `m3pod mcp --http` starts the Streamable HTTP MCP transport at `/mcp`.
- SSE and JSON responses, session management with `Mcp-Session-Id`, bearer authentication, and Origin validation.

## [0.5.0] - 2026-12-26

### Added

- `m3pod thread attach / exec / detach` to manage workers by M3 Code thread ID.
- `thread attach --preview-port` to forward a port to the host loopback address.
- The stdio MCP server `m3pod mcp` and an [M3 Code / Codex skill](skills/m3pod/SKILL.md).

## [0.4.0] - 2026-12-26

### Added

- `m3pod git push`, which pushes commits from the host after receiving them as a `git bundle`, without giving SSH keys to workers.
- Allow lists for destination branches and remote URLs. Pushes to `main`, `master`, and `release/*`, and force pushes, are rejected.
- A JSONL audit log of Git Broker operations, shown with `m3pod git audit`.

## [0.3.0] - 2026-12-26

### Added

- `m3pod router`, which serves the noVNC screens of multiple workers through one host port (default `18443`).
- A `/sessions/` list that opens `/sessions/<worker>/vnc.html` for each worker.
- Token authentication and Origin validation for the router, with README instructions for viewing from a phone or computer over Tailscale Serve.

## [0.2.0] - 2026-12-26

### Added

- `stats` for worker resource usage, `info NAME` for per-worker details, and `prune` to remove stopped managed containers and Podman dangling images.
- `--playwright`, `--agents`, and `--cjk-fonts` options for `m3pod build`, so the `Containerfile` can include Playwright, agent CLIs (Claude Code / Codex), and CJK fonts.
- An end-to-end script for the full image ([tests/e2e_full_verify.sh](tests/e2e_full_verify.sh)) that checks Playwright Chromium rendering and screenshots, and `claude` / `codex` startup, as a non-root user in `mode=sandbox`.
- An [SVG release header](docs/assets/release-v0.2.0-header.svg) and a [PowerShell script](scripts/render_header.ps1) that regenerates its 2x PNG.

### Fixed

- Improved SIGTERM handling in `worker/entrypoint.sh`, removing the 10-second timeout wait on `destroy` and `reset`.

## [0.1.0] - 2026-12-26

### Added

- A CLI MVP that creates, lists, runs commands in, and destroys Podman workers.
- A [Containerfile](Containerfile) that builds the worker environment.
- An on-demand virtual display per worker using Xvfb, x11vnc, and noVNC.
- `checkpoint` and `restore` for workspace data, and `reset` to rebuild the OS environment while keeping `/workspace`.
- Support for a dedicated WSL2 environment that stores data on drive G. When Podman is not found on Windows, `m3pod.cmd` forwards commands to that WSL2 environment.
- Ubuntu and Windows unit tests in CI, plus the [design notes](docs/DESIGN.md), [roadmap](docs/ROADMAP.md), and [release plan](docs/RELEASE_PLAN.md) (in Japanese).
