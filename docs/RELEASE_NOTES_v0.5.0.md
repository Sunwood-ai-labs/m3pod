![m3pod v0.5.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.5.0-header.png)

# m3pod v0.5.0 — M3 Code ネイティブ連携

## Phase 5 のハイライト

UI 修正とテスト更新を別々のスレッドで進めるとき、実行先をスレッド ID で指定できます。開発サーバーのポート番号が同じでも、ホストでは別々の URL で確認できます。

## 主な機能

- **スレッド連動ワーカー** — `thread attach` で割り当て、`thread exec` でコマンドを実行します。
- **プレビュー転送** — `--preview-port` にワーカー内のポートを指定すると、ホストのループバックアドレスからアクセスできます。
- **エージェント連携** — `m3pod mcp` で stdio サーバーを起動できます。[M3 Code / Codex 用スキル](../skills/m3pod/SKILL.md) も同梱しました。

```bash
m3pod thread attach thread-01 --preview-port 3000
m3pod thread exec thread-01 -- pwd
```

ワーカー内で開発サーバーを起動し、`attach` が返した URL を開きます。作業を保存したら `m3pod thread detach thread-01` でコンテナを削除します。作業ボリュームは既定で残ります。

## M3 Code の MCP 設定

M3 Code の MCP 設定例です。PATH に `m3pod` がない場合は `command` に実行ファイルの絶対パスを指定してください。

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

## 実機での検証結果（Gドライブ専用 WSL2 Podman 4.9.3）

[M3 Code 連携 E2E 検証スクリプト](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.5.0/tests/e2e_m3code_verify.sh)および単体テストで以下を確認しました。

- **スレッド連動 & べき等再利用**: `m3pod thread attach` でワーカーを自動作成し、同一スレッド ID の再実行で既存ワーカーが再利用されることを確認
- **プレビューポート転送**: ワーカー内 HTTP サーバー（8080）へホスト側ループバック転送 URL からアクセスし、レスポンス本文を取得（`M3CODE_BRIDGE_E2E_PASSED`）
- **stdio MCP サーバー**: `m3pod mcp` へ JSON-RPC 2.0（`initialize` / `tools/list` / `m3pod_thread_list`）を送信し、実稼働中のスレッドが返ることを確認
- **単体テスト**: `python -m unittest discover -s tests -v` **37/37 合格**

## 次のリリース — v1.0.0

Linux でワーカーを運用するための Quadlet と、`linux/amd64`・`linux/arm64` 向けのマルチアーチイメージを配布する予定です。[リリース計画](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.5.0/docs/RELEASE_PLAN.md)
