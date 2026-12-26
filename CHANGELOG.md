# Changelog

主な変更を [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) の形式で記録します。

## [Unreleased]

## [0.5.1] - 2026-12-26

### Added

- `m3pod mcp --http` で Streamable HTTP MCP トランスポート（`/mcp`）を起動できるようにした。
- SSE / JSON 応答、`Mcp-Session-Id` によるセッション管理、Bearer 認証、Origin 検証に対応。

## [0.5.0] - 2026-12-26

### Added

- M3 Code のスレッド ID でワーカーを操作する `m3pod thread attach / exec / detach`。
- `thread attach --preview-port` によるホストのループバックアドレスへのポート転送。
- stdio MCP サーバー `m3pod mcp` と [M3 Code / Codex 用スキル](skills/m3pod/SKILL.md)。

## [0.4.0] - 2026-12-26

### Added

- `m3pod git push` を追加。ワーカーに SSH 鍵を渡さず、`git bundle` で受け取ったコミットをホストから push できる。
- 送信先ブランチとリモート URL の許可設定を追加。`main`、`master`、`release/*` への push と force push を拒否する。
- Git Broker の操作結果を JSONL に記録し、`m3pod git audit` で直近の履歴を表示できるようにした。

## [0.3.0] - 2026-12-26

### Added

- `m3pod router` で複数ワーカーの noVNC 画面をホストの1ポートに集約。既定ポートは `18443`。
- `/sessions/` の一覧から各ワーカーの `/sessions/<worker>/vnc.html` を開けるようにした。
- ルーターにトークン認証と Origin 検証を追加。Tailscale Serve 経由でスマホ・PC から閲覧する手順を README に掲載。

## [0.2.0] - 2026-12-26

### Added

- ワーカーのリソース使用量を表示する `stats`、個別の詳細を表示する `info NAME`、停止中の管理対象コンテナと Podman 全体の dangling イメージを削除する `prune` を追加。
- `m3pod build` に `--playwright`、`--agents`、`--cjk-fonts` を追加。`Containerfile` で Playwright、エージェント用 CLI（Claude Code / Codex）、日中韓フォントを選んで組み込めるようにした。
- フル構成イメージの実機 E2E 検証スクリプト（[tests/e2e_full_verify.sh](tests/e2e_full_verify.sh)）を追加し、非 root `mode=sandbox` での Playwright Chromium 描画・スクショ撮影と `claude` / `codex` 起動を確認。
- [SVG 形式のリリースヘッダー](docs/assets/release-v0.2.0-header.svg) と、2 倍解像度の PNG を再生成する [PowerShell スクリプト](scripts/render_header.ps1) を追加。

### Fixed

- `worker/entrypoint.sh` の SIGTERM ハンドリングを改善し、`destroy` / `reset` 時の 10 秒タイムアウト待ちを解消。

## [0.1.0] - 2026-12-26

### Added

- CLI の MVP で Podman ワーカーの作成、一覧表示、コマンド実行、破棄に対応。
- ワーカーの実行環境を構築する [Containerfile](Containerfile) を追加。
- Xvfb、x11vnc、noVNC を組み合わせ、ワーカーごとに必要なときだけ仮想画面を起動・停止できるようにした。
- `checkpoint` と `restore` で作業データを保存・復元し、`reset` で `/workspace` を維持したまま OS 環境を再作成できるようにした。
- G ドライブにデータを置く専用 WSL2 環境に対応。Windows の `m3pod.cmd` は Windows 側に Podman が見つからない場合、利用可能な専用 WSL2 環境へ自動で処理を振り分ける。
- Ubuntu と Windows の単体テストを CI に追加。[設計書](docs/DESIGN.md)、[ロードマップ](docs/ROADMAP.md)、[リリース計画](docs/RELEASE_PLAN.md) を整備。
