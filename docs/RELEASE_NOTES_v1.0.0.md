![m3pod v1.0.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v1.0.0-header.png)

# m3pod v1.0.0 — First stable release

Give each M3 Code thread a Linux worker, inspect its desktop in a browser, and push its commits with host credentials. Version 1.0.0 adds a Linux installer, systemd user services, and a multi-architecture worker image release workflow.

## Highlights from v0.1.0 through v1.0.0

| Release | Highlights |
|---|---|
| v0.1.0 | Run isolated workers with rootless Podman, open an Xvfb desktop through noVNC on demand, and restore workspace checkpoints. |
| v0.2.0 | Inspect resource usage with `stats` and `info`. Choose Playwright, agent CLIs, and CJK fonts at build time. |
| v0.3.0 | Route multiple desktops through one port and switch between them from a phone or computer over Tailscale. |
| v0.4.0 | Use Git Broker to check branch and remote policies and push from the host while keeping SSH keys out of workers. |
| v0.5.0 | Manage workers by M3 Code thread ID, forward preview ports, and connect local MCP clients over stdio. |
| v0.5.1 | Connect remote MCP clients over Streamable HTTP at `/mcp` with session management, bearer authentication, and Origin validation. |
| v1.0.0 | Install the router and MCP server as systemd user services, manage workers with Quadlet, and uninstall without removing worker data. |

## Multi-architecture images on GHCR

Pushing a `v*` tag triggers the [release workflow](https://github.com/Sunwood-ai-labs/m3pod/blob/v1.0.0/.github/workflows/release-image.yml) to build and publish one image for `linux/amd64` and `linux/arm64`. Manual workflow runs build both targets without publishing. Once the release image is available, Podman selects the matching architecture automatically.

```bash
podman pull ghcr.io/sunwood-ai-labs/m3pod-worker:v1.0.0
```

## Verification results

All 39 Python unit tests passed locally on Windows. The suite covers the CLI, screen router, Git Broker, and M3 Code integration. The release workflow published the image, and its GHCR manifest lists `linux/amd64` and `linux/arm64` without authentication. Running the published image and starting the systemd services were not verified.

To reproduce the unit test run from the repository root, run `python3 -m unittest discover -s tests -v`.

[Linux installation with Quadlet](https://github.com/Sunwood-ai-labs/m3pod/blob/v1.0.0/README.md#linux-with-quadlet) · [Changelog](https://github.com/Sunwood-ai-labs/m3pod/blob/v1.0.0/CHANGELOG.md)
