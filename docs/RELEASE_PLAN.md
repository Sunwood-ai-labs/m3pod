# m3pod リリース計画

`m3pod` のバージョニング方針、各リリースの到達基準、配布チャネル、品質ゲートを定めます。

---

## 1. バージョニング方針

Semantic Versioning（`vMAJOR.MINOR.PATCH`）を採用します。

- **`v0.x.y`（Alpha / Beta 期）**: 機能追加ごとに MINOR を上げ、バグ修正・セキュリティ修正で PATCH を上げる。CLI オプションや設定形式に破壊的変更が入る場合はリリースノートに明記する。
- **`v1.0.0`（安定版）**: CLI インターフェース、チェックポイント形式、Quadlet 設定、マルチアーチ OCI イメージの互換性を保証する。

---

## 2. リリースライン（`v0.1.0` → `v1.0.0`）

| バージョン | 対応 Phase | テーマ | 含まれる主な成果物 | リリース判定ゲート（必須） | 状態 |
|---|---|---|---|---|---|
| **`v0.1.0`** | Phase 1 | **CLI MVP & Gドライブ / WSL2 基盤** | `Containerfile`、`m3pod` CLI、オンデマンド仮想画面（`Xvfb + x11vnc + noVNC`）、`checkpoint / restore / reset`、Windows `m3pod.cmd` の WSL2 自動ルーティング | 単体テスト全パス＋WSL2 Podman 上での `tests/e2e_verify.sh` 全パス（`ALL_E2E_CHECKS_PASSED`） | **✅ 公開済み** |
| **`v0.2.0`** | Phase 2 | **ブラウザ＆エージェント実戦版** | Playwright / Chromium 同梱（非 root `mode=sandbox` 検証）、Claude Code / Codex CLI 導入オプション、SIGTERM 即停止修正反映、日本語フォント選択ビルド、`stats` / `info` / `prune` | 実機で非 root Playwright Chromium 描画＆スクショ・`claude` / `codex` 起動確認（`latest`: 1.04 GB / `full`: 2.68 GB） | **✅ 公開済み** |
| **`v0.3.0`** | Phase 3 | **Tailscale Serve 画面ルーター版** | ホスト側画面ルーター（`/sessions/<worker>/` 集約）、セッション一覧 UI、ルーターのトークン認証と Origin 検証 | LAN 露出ゼロで PC / スマホから Tailscale HTTPS 経由の複数画面切替を確認 | **✅ 公開済み** |
| **`v0.4.0`** | Phase 4 | **Git Broker（認証分離）版** | `git bundle` 経由のホスト側 Git Broker、許可ブランチ限定 push、`main` 直 push / force push 拒否、JSONL 監査ログ | ワーカーから長期 SSH 鍵・秘密鍵へアクセス不可、許可外ブランチへの push 拒否テスト合格 | **✅ 公開済み** |
| **`v0.5.0`** | Phase 5 | **M3 Code 連携版** | スレッド別ワーカー、プレビューポート転送、stdio MCP サーバー、M3 Code 用スキル | M3 Code 上の新規スレッド作成→独立ワーカー稼働→終了整理の通し検証 | **✅ 公開済み** |
| **`v0.5.1`** | Phase 5 | **Streamable HTTP MCP** | `/mcp`、Bearer 認証、Origin 検証、セッション管理 | HTTP 経由の MCP 接続と認証の検証 | **✅ 公開済み** |
| **`v1.0.0`** | Phase 6 | **Linux 本番 Quadlet & マルチアーチ安定版** | `~/.config/containers/systemd/` Quadlet 一式、`install.sh` / `uninstall.sh`、`linux/amd64` + `linux/arm64` イメージ公開、Btrfs / ZFS スナップショット対応 | amd64（Linux / WSL2）＋ arm64（Raspberry Pi 5 / Apple Silicon）実機で同一 E2E 合格、撤去テスト合格 | **✅ 準備完了（今回安定版リリース）** |


---

## 3. 配布チャネル

1. **ソースコード & CLI**: GitHub Releases（`https://github.com/Sunwood-ai-labs/m3pod/releases`）
   - タグ付け（`vX.Y.Z`）ごとにリリースノート・変更点・互換性メモを公開。
2. **ワーカー OCI イメージ（`v1.0.0` で自動化）**: GitHub Container Registry（GHCR）
   - `ghcr.io/sunwood-ai-labs/m3pod-worker:v1.0.0`（バージョン固定・digest 再現可能）
   - `ghcr.io/sunwood-ai-labs/m3pod-worker:latest`
   - `linux/amd64` + `linux/arm64` のマルチアーチマニフェストを自動ビルド。

---

## 4. リリース前チェックリスト（品質ゲート）

毎回のタグ付け・リリース前に以下をすべて確認します。

1. **自動テスト（CI）**: `.github/workflows/ci.yml` で Linux / Windows 両方の単体テスト（`tests/test_m3pod_cli.py`）がグリーンであること。
2. **実機 E2E テスト**: Podman 実機（`G:\` WSL2 または Linux ホスト）で `tests/e2e_verify.sh` が `ALL_E2E_CHECKS_PASSED` で通ること。
3. **セキュリティ境界チェック**:
   - デフォルトで `127.0.0.1` 限定バインド、`no-new-privileges:true`、ホストホーム / SSH 鍵 / Podman ソケット非マウントが維持されていること。
   - リポジトリ内に秘密情報・個人トークン・ローカル専用パスが混入していないこと。
4. **ディスク容量チェック**: ワーカーイメージの肥大化がないか（`podman images` のサイズをリリースノートに記載）。
5. **ドキュメント同期**: `README.md`、`docs/ROADMAP.md`、`docs/RELEASE_PLAN.md` のステータスとコマンド例が最新実装と一致していること。

---

## 5. ロールバック・互換性方針

- **イメージのダウングレード**: `m3pod reset <worker> --image ghcr.io/sunwood-ai-labs/m3pod-worker:v0.x.y` で作業ボリューム（`/workspace`）を保持したまま旧バージョン OS へ戻せる設計を維持します。
- **チェックポイント形式**: `.tar.gz` ベースのチェックポイントは後方互換を維持し、形式変更時は移行スクリプトを同梱します。
- **既存ホスト保護**: どのバージョンでも `uninstall` でユーザーの作業データや既存 SSH / Tailscale 設定を消さないことを必須条件とします。
