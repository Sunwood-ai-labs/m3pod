![m3pod v0.5.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.5.0-header.png)

# m3pod v0.5.0 — Native M3 Code integration

Phase 5 lets you target a worker by thread ID. Work on a UI change in one thread and update tests in another. Even when both development servers use the same port, each gets its own preview URL on the host.

## Attach a worker and open a preview

Use `thread attach` to assign a worker and `thread exec` to run commands in it. Set `--preview-port` to the port inside the worker that you want to reach through the host’s loopback interface.

```bash
m3pod thread attach thread-01 --preview-port 3000
m3pod thread exec thread-01 -- pwd
```

Start the development server inside the worker and open the URL returned by `attach`. After saving your work, run `m3pod thread detach thread-01` to remove the container. The workspace volume is retained by default.

## Configure MCP in M3 Code

`m3pod mcp` starts an MCP server over stdio. This release also includes an [M3 Code and Codex skill](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.5.0/skills/m3pod/SKILL.md).

Add the following server to your M3 Code MCP configuration. If `m3pod` is outside your `PATH`, set `command` to the executable’s absolute path.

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

## Verification

The [M3 Code integration end-to-end suite](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.5.0/tests/e2e_m3code_verify.sh) and unit tests ran on a dedicated WSL2 installation on drive G with Podman 4.9.3.

- **Worker reuse** — `m3pod thread attach` created a worker automatically. Repeating the command with the same thread ID reused that worker.
- **Preview forwarding** — A request to the host’s loopback URL retrieved the response body from an HTTP server on port 8080 inside the worker (`M3CODE_BRIDGE_E2E_PASSED`).
- **MCP over stdio** — JSON-RPC 2.0 requests to `m3pod mcp` exercised `initialize`, `tools/list`, and `m3pod_thread_list`. The server returned the active thread.
- **Unit tests** — **37/37 passed** with `python -m unittest discover -s tests -v`.

## Planned for v1.0.0

We plan to ship Quadlet support for running workers on Linux and multi-architecture images for `linux/amd64` and `linux/arm64`. See the [release plan (Japanese)](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.5.0/docs/RELEASE_PLAN.md).
