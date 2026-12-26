# m3pod v0.5.1 — Streamable HTTP で MCP に接続

2026-12-26

別の端末の M3 Code から、Tailscale Serve 経由でホストの MCP サーバーに接続できます。ローカルで stdio を使う場合は、引き続き `m3pod mcp` で起動できます。

## M3 Code から Tailscale Serve 経由で接続する

ホストで Streamable HTTP サーバーを起動します。

```bash
m3pod mcp --http --port 18444
```

トークンを指定する場合は起動時に `--token "$MCP_TOKEN"` を追加します。別のターミナルで Tailscale Serve を設定します。すでに noVNC ルーターが同じ HTTPS ポートを使っている場合は、MCP 用に別の HTTPS ポートを選んでください。

```bash
tailscale serve --bg http://127.0.0.1:18444
```

同じ Tailnet の端末で、M3 Code の MCP 接続先に Serve が表示した HTTPS URL の末尾に `/mcp` を付けた URL（例 `https://<host>.<tailnet>.ts.net/mcp`）を指定します。`POST /mcp` のリクエストには `Authorization: Bearer <token>` を設定し、`<token>` をサーバーのトークンに置き換えてください。接続後はツール一覧に `m3pod_thread_list` があることを確認します。

## HTTP クライアントの実装

サーバーは Bearer 認証と Origin 検証を行い、JSON または Server-Sent Events（SSE）で応答します。初期化時に受け取った `Mcp-Session-Id` を以降のリクエストヘッダーに含めます。
