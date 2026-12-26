![m3pod v0.3.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.3.0-header.png)

# m3pod v0.3.0 — Tailscale Serve で複数の画面をひとつの URL に

## Phase 3 のハイライト

スマホで UI の修正を確認し、次にテスト用ワーカーの進捗を見る。v0.3.0 では、どちらも同じセッション一覧から開けます。ブックマークするのは `/sessions/` の1か所です。ワーカーごとのポート番号を覚える必要はありません。

## 主な機能

- **画面ルーター**　`m3pod router --port 18443` がホスト上で各ワーカーの noVNC への接続を振り分けます。
- **セッション一覧**　`/sessions/` でワーカーを選ぶと、たとえば `feat-ui` の画面が `/sessions/feat-ui/vnc.html` で開きます。
- **アクセス制御**　ルーターはトークンで接続を認証し、Origin を検証します。ワーカー側の VNC パスワードとは別に管理します。
- **Tailscale Serve 連携**　ホストの `http://127.0.0.1:18443` を Serve に転送先として指定すると、同じ Tailnet のスマホや PC から HTTPS で一覧を開けます。

[README の起動・閲覧手順](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.3.0/README.md) では、2つのワーカーを起動して画面を切り替えるまでを紹介しています。

## 実機での検証結果（Gドライブ専用 WSL2 Podman 4.9.3）

[ルーター E2E 検証スクリプト](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.3.0/tests/e2e_router_verify.sh)および単体テストで以下を確認しました。

- **認証 & Origin 制限**: 未認証アクセス `401`、不正 `Origin` ヘッダー `403` を確認
- **セッション一覧 & JSON API**: 2 ワーカー（`demo-a`, `demo-b`）が `/` ダッシュボードおよび `/api/sessions` で自動検出されることを確認
- **noVNC 中継**: `/sessions/demo-a/vnc.html`・`/sessions/demo-b/vnc.html` ともにルーター経由で `200`、存在しないワーカーは `404`（`ROUTER_E2E_PASSED`）
- **単体テスト**: `python -m unittest discover -s tests -v` **21/21 合格**（WebSocket `101 Switching Protocols` 双方向中継含む）

## 次の v0.4.0 では Git Broker を予定

Git の認証情報をホスト側で管理し、ワーカーに長期の SSH 鍵を渡さずに作業ブランチへ push できる仕組みを計画しています。許可するブランチを限定し、main への直接 push や force push を拒否する方針です。
