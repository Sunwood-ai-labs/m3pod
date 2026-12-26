# m3pod ロードマップ

`m3pod` は「1スレッド＝1使い捨て Rootless Podman コンテナ」を軸に、本家 `t3os` の強み（エージェント特化 Linux 環境＋スレッドごとの独立仮想画面）を取り込みつつ、X リプ欄で指摘された課題（破壊半径・ロールバック不可・ARM64 非対応・既存ホスト無破壊導入・Windows 未検証）を段階的に解消していきます。

---

## 全体マイルストーン

| Phase | テーマ | 主な実装内容 | 完了条件（受け入れ基準） | 状態 |
|---|---|---|---|---|
| **Phase 1** | **CLI MVP & Gドライブ / WSL2 実行基盤** | `Containerfile`、`m3pod` CLI（`doctor / build / create / ls / exec / shell / display / checkpoint / restore / reset / logs / destroy`）、`Xvfb + Openbox + x11vnc + noVNC`、Windows `m3pod.cmd` の WSL2 自動ルーティング | 2 ワーカー並列・隔離・noVNC HTTP 200・スクショ・破壊＆復元・OS リセットの E2E 全項目パス（`ALL_E2E_CHECKS_PASSED`） | **✅ 完了** |
| **Phase 2** | **ブラウザ＆エージェント実戦投入** | Chromium / Playwright 同梱（非 root + seccomp 検証）、Claude Code / Codex / Antigravity CLI 導入オプション、`entrypoint.sh` SIGTERM 修正版の再ビルド、日本語フォント選択ビルド（`ENABLE_CJK_FONTS=1`）、`stats` / `info` / `prune` 追加 | ワーカー内で非 root `mode=sandbox` の Playwright Chromium 描画＆スクショ、`claude` / `codex` 起動、SIGTERM 即停止を実機確認 | **✅ 完了（v0.2.0）** |
| **Phase 3** | **Tailscale Serve 画面ルーター＆スマホ閲覧** | ホスト側画面ルーター（`https://<host>.<tailnet>.ts.net/sessions/<worker>/` へ集約）、セッション一覧ダッシュボード、VNC パスワード自動生成＋Origin / Tailscale ユーザー検証 | 複数ワーカーの画面を LAN 非公開のまま、手元 PC / スマホから Tailscale HTTPS で切り替えて閲覧・操作可能 | **🔜 次の一手** |
| **Phase 4** | **Git Broker（認証分離・安全な push）** | ホスト側 Git Credential Broker、GitHub App 短命トークン（1時間失効）、許可ブランチ限定 push、`main` 直 push / force push 禁止、操作監査ログ | ワーカー内に長期 SSH 鍵を置かずに clone〜ローカルコミット〜許可ブランチ push まで完結し、許可外ブランチへの push が確実に拒否される | 予定 |
| **Phase 5** | **M3 Code ネイティブ連携** | M3 Code の Linked environments / カスタム環境アダプター検証、スレッド ID とワーカー ID の自動紐付け、プレビューサーバー自動転送 | M3 Code 上で新規スレッドを立てると自動で独立した `m3pod` ワーカーが割り当てられ、閉じると整理される | 予定 |
| **Phase 6** | **Linux 本番 Quadlet & マルチアーチ配布** | Linux ホスト向け Quadlet（`~/.config/containers/systemd/`）＋ `install.sh` / `uninstall.sh`、`linux/amd64` + `linux/arm64` マルチアーチビルド＆GitHub Releases / GHCR 配布、Btrfs / ZFS 高速スナップショット対応 | Proxmox / ホームラボ Linux / Raspberry Pi 5 / Apple Silicon（Podman Machine）の同一テスト合格 | 予定 |

---

## あえて `m3pod` の MVP〜中盤でやらないこと（割り切り）
- **Docker-in-Docker / Podman-in-Podman の強制**: ホストソケット共有は隔離を壊すため非採用。DB/Redis 等が必要ならワーカー専用 Pod のサイドカー、コンテナビルドや特権操作は使い捨て VM へ逃がす。
- **ホスト OS のディスク初期化・グローバル設定改変**: 既存ホームラボ・Windows PC と無破壊共存することを最優先にする。
- **Tailscale Funnel によるインターネット公開**: 閲覧経路はローカル `127.0.0.1` または Tailnet 内 HTTPS（Tailscale Serve）に限定する。

---

バージョニング・配布チャネル・各リリースの判定ゲートは [docs/RELEASE_PLAN.md](RELEASE_PLAN.md) を参照してください。
