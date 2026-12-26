![m3pod v0.2.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.2.0-header.png)

## ハイライト

m3pod v0.2.0 は、**Playwright Chromium・Claude Code・Codex CLI を選択同梱できる実戦向けリリース**です。  
デフォルトのワーカーイメージは引き続き軽量（**1.04 GB**）のまま維持しつつ、必要なときだけ `--playwright`・`--agents`・`--cjk-fonts` を付けてフル機能イメージをビルドできます。

あわせて、日常運用のための **`stats` / `info` / `prune`** コマンド、SIGTERM 受信時の即停止改善、SVG ベースのリリースヘッダー自動生成スクリプトを追加しました。

## 主な変更点

- **選択式ビルドオプション（`m3pod build`）**
  - `--playwright`: Playwright + Chromium（依存ライブラリ込み、非 root の `agent` ユーザーで利用可能）
  - `--agents`: `@anthropic-ai/claude-code` と `@openai/codex` をグローバル導入
  - `--cjk-fonts`: `fonts-noto-cjk` を追加導入
- **運用コマンドの追加**
  - `m3pod stats`: 稼働中ワーカーの CPU・メモリ・PID 使用量を表示
  - `m3pod info <name>`: ワーカーの状態・イメージ・ボリューム・noVNC ポート・チェックポイント件数を表示
  - `m3pod prune`: 停止中の管理対象コンテナと dangling イメージを掃除し、ディスク使用量を表示
- **停止速度と品質の改善**
  - `worker/entrypoint.sh` の SIGTERM ハンドリングを改善し、`destroy` / `reset` 時の 10 秒待ちを解消
  - SVG から 2x PNG（3200×1280）を再生成する `scripts/render_header.ps1` を追加

## 実機での検証結果（Gドライブ専用 WSL2 Podman 4.9.3）

[E2E 検証スクリプト（フル版）](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/tests/e2e_full_verify.sh)および単体テストで以下を確認しました。

| 検証項目 | 実測結果 |
|---|---|
| イメージサイズ | `m3pod-worker:latest` = **1.04 GB** / `m3pod-worker:full`（`--playwright --agents`）= **2.68 GB** |
| エージェント CLI（非 root `agent`） | `claude`（`2.1.358`）/ `codex`（`codex-cli 0.180.0`）ともに起動確認 |
| Playwright Chromium 描画 | 非 root・**`mode=sandbox`（`--no-sandbox` 不要）** でローカル HTTP ページを描画し、PNG スクショ（14 KB）生成成功 |
| 運用コマンド & SIGTERM | `info` / `stats` / `prune` 正常動作、`destroy` は SIGTERM 警告ゼロ・**3.36 秒**で完了 |
| 単体テスト | `python -m unittest discover -s tests -v` **14/14 合格** |

## 次のリリース v0.3.0

Phase 3 として、複数ワーカーの仮想画面を LAN 非公開のまま `https://<host>.<tailnet>.ts.net/sessions/<worker>/` に集約する **Tailscale Serve 画面ルーター＆セッション一覧 UI** を実装予定です。

[クイックスタート](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/README.md#クイックスタート) · [ロードマップ](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/docs/ROADMAP.md) · [リリース計画](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.2.0/docs/RELEASE_PLAN.md)
