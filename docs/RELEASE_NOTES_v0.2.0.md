![m3pod v0.2.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.2.0-header.png)

# m3pod v0.2.0 — Optional browser and agent tools

The default worker image stays at **1.04 GB**. Choose which tools to include at build time, from Chromium and Playwright to Claude Code, Codex CLI, and CJK fonts.

## Build options

Combine these flags with `m3pod build` to customize the image.

| Flag | What it installs |
|---|---|
| `--playwright` | Playwright, Chromium, and their dependencies, ready for the non-root `agent` user |
| `--agents` | Global installations of `@anthropic-ai/claude-code` and `@openai/codex` |
| `--cjk-fonts` | The `fonts-noto-cjk` package |

## Worker operations

- `m3pod stats` shows CPU, memory, and PID usage for running workers.
- `m3pod info <name>` shows worker status, image, volume, noVNC port, and checkpoint count.
- `m3pod prune` removes stopped managed containers and dangling images, then reports disk usage.

Updated SIGTERM handling in `worker/entrypoint.sh` eliminates the 10-second wait during `destroy` and `reset`. The new `scripts/render_header.ps1` script regenerates release headers from SVG as 2× PNGs (3200 × 1280).

## Verification

The [full end-to-end suite](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/tests/e2e_full_verify.sh) and unit tests ran on a dedicated WSL2 installation on drive G with Podman 4.9.3.

| Check | Result |
|---|---|
| Image size | `m3pod-worker:latest` measured **1.04 GB**. `m3pod-worker:full` built with `--playwright --agents` measured **2.68 GB**. |
| Agent CLIs | Both `claude` (`2.1.358`) and `codex` (`codex-cli 0.180.0`) started as the non-root `agent` user. |
| Playwright and Chromium | Chromium rendered a local HTTP page as a non-root user in `mode=sandbox` without `--no-sandbox` and saved a 14 KB PNG screenshot. |
| Operations and shutdown | `info`, `stats`, and `prune` passed. `destroy` finished in **3.36 seconds** with no SIGTERM warnings. |
| Unit tests | **14/14 passed** with `python -m unittest discover -s tests -v`. |

## Planned for v0.3.0

Phase 3 will introduce a Tailscale Serve display router and session list. The planned route, `https://<host>.<tailnet>.ts.net/sessions/<worker>/`, will bring worker desktops together without exposing them to the LAN.

[Quick start](https://github.com/Sunwood-ai-labs/m3pod/blob/main/README.md#quick-start) · [Roadmap (Japanese)](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/docs/ROADMAP.md) · [Release plan (Japanese)](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/docs/RELEASE_PLAN.md)
