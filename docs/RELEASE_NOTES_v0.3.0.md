![m3pod v0.3.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.3.0-header.png)

# m3pod v0.3.0 — One URL for worker desktops with Tailscale Serve

Bookmark `/sessions/` to check a UI change on your phone, then switch to the worker running your tests. Phase 3 brings every desktop into one session list, so you no longer need to remember individual port numbers.

## Features

- **Display routing** — Run `m3pod router --port 18443` on the host to route connections to each worker’s noVNC server.
- **Session list** — Select a worker at `/sessions/`. For example, `feat-ui` opens at `/sessions/feat-ui/vnc.html`.
- **Access control** — The router authenticates connections with a token and validates the `Origin` header. The router token is independent of each worker’s VNC password.
- **Tailscale Serve** — Set `http://127.0.0.1:18443` as the Serve forwarding target to open the list over HTTPS from a phone or computer on the same tailnet.

The [README walkthrough](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.3.0/README.md) shows how to start two workers and switch between their desktops.

## Verification

The [router end-to-end suite](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.3.0/tests/e2e_router_verify.sh) and unit tests ran on a dedicated WSL2 installation on drive G with Podman 4.9.3.

- **Access control** — Unauthenticated requests returned `401`. An invalid `Origin` returned `403`.
- **Discovery** — The dashboard at `/` and the JSON API at `/api/sessions` automatically detected both `demo-a` and `demo-b`.
- **noVNC routing** — Both `/sessions/demo-a/vnc.html` and `/sessions/demo-b/vnc.html` returned `200` through the router. A missing worker returned `404` (`ROUTER_E2E_PASSED`).
- **Unit tests** — **21/21 passed** with `python -m unittest discover -s tests -v`, including bidirectional WebSocket forwarding after `101 Switching Protocols`.

## Planned for v0.4.0

Git Broker will keep Git credentials on the host so workers can push to approved branches without receiving long-lived SSH keys. The planned policy blocks direct pushes to `main` and all force pushes.
