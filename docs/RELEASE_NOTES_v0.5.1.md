![m3pod v0.5.1](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.5.1-header.png)

# m3pod v0.5.1 — MCP over Streamable HTTP

2026-12-26

M3 Code can now connect to the host’s MCP server from another device through Tailscale Serve. For local connections over stdio, continue to use `m3pod mcp`.

## Connect M3 Code through Tailscale Serve

Start the Streamable HTTP server on the host.

```bash
m3pod mcp --http --port 18444
```

To supply your own token, add `--token "$MCP_TOKEN"` at startup. Configure Tailscale Serve in a second terminal. If the noVNC router already uses the same HTTPS port, choose a different HTTPS port for MCP.

```bash
tailscale serve --bg http://127.0.0.1:18444
```

On another device in the same tailnet, append `/mcp` to the HTTPS URL printed by Serve and enter it as the MCP endpoint in M3 Code. For example, use `https://<host>.<tailnet>.ts.net/mcp`.

Send `Authorization: Bearer <token>` with each `POST /mcp` request, replacing `<token>` with the server token. After connecting, check that `m3pod_thread_list` appears in the tool list.

## HTTP client support

The server authenticates bearer tokens, validates the `Origin` header, and returns either JSON or server-sent events (SSE). Save the `Mcp-Session-Id` response header from initialization and include it in subsequent request headers.

## Verification

- **Live HTTP/SSE check** — The Streamable HTTP transport passed live testing (`STREAMABLE_MCP_LIVE_PASSED`).
- **Unit tests** — **39/39 passed**.
