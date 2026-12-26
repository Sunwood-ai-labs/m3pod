![m3pod v0.1.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.1.0-header.png)

# m3pod v0.1.0 — Linux workers for M3 Code threads

The first m3pod CLI release lets you create a Linux worker for each M3 Code thread. Run tasks side by side on an existing Linux or WSL2 host, each with its own workspace and virtual desktop.

Use `reset` to rebuild a worker while keeping its files. To roll back file changes too, save a `checkpoint` before you start and run `restore` when you need it.

## Features

- **Worker management** — Clone a repository with `create --repo`, then use `exec` or `shell` to work in it. Set CPU, memory, and process limits per worker.
- **Virtual desktops** — `display start` launches Xvfb, Openbox, x11vnc, and noVNC so you can view the desktop in a local browser.
- **Checkpoints** — Save `/workspace` to the host, including uncommitted changes. List saved snapshots with `checkpoints`.
- **Windows support** — `bin\m3pod.cmd` uses Podman on Windows when available. Otherwise, it delegates to the configured WSL2 distribution if available.

## Verification

All [end-to-end checks](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.1.0/tests/e2e_verify.sh) passed on WSL2 with Podman 4.9.3 and a **1.04 GB** worker image.

| Check | Result |
|---|---|
| Two concurrent workers | Each worker retained different contents at the same file path. |
| Virtual desktops | Both noVNC endpoints returned HTTP 200, and screen capture succeeded on both workers. |
| `checkpoint` / `restore` | Restoring recovered a deleted file and removed a file added after the checkpoint. |
| `reset` | Files in `/workspace` survived. Files added to the OS layer were removed. |

## Known limitations

- This standalone CLI requires you to track thread-to-worker assignments manually. The image does not include Chromium, Playwright, or agent CLIs.
- Checkpoints cover only `/workspace`. They exclude running processes and desktop state. **`restore` deletes the current workspace files before extracting the archive.**
- Workers share the Linux kernel. noVNC binds to loopback only. VNC passwords are optional.
- Testing covered WSL2 only. Other operating systems and CPU architectures remain unverified.

## Planned for v0.2.0

We plan to bundle Chromium and Playwright, offer optional Claude Code and Codex CLI installation, add a Japanese font build option, and improve SIGTERM handling. We also plan to test an agent starting a web app, inspecting it in a browser, and fixing rendering issues inside a worker.

[Quick start](https://github.com/Sunwood-ai-labs/m3pod/blob/main/README.md#quick-start) · [Release plan (Japanese)](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.1.0/docs/RELEASE_PLAN.md)
