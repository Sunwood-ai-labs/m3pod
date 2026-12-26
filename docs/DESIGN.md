# m3pod 設計書

## 1. 背景と目的

Theo（`@theo`）が公開した `t3os` は「人間ではなく AI エージェントが引っかからずに動くこと」に特化した Ubuntu ベースのヘッドレス OS です。  
一方で、公式ドキュメントおよび X の反応から次の実運用上の課題が見えてきました。

1. **破壊半径が大きい**: パスワードなし `sudo`＋GitHub SSH 鍵プリロード＋ロールバック不可のため、1 回の誤コマンドで環境やリポジトリを壊すリスクがある。
2. **ARM64 非対応**: Apple Silicon / Raspberry Pi / ARM サーバーでは動かない。
3. **既存ホストへの無破壊導入ができない**: 専用 PC のディスクを丸ごと消去する前提であり、ホームラボや普段の Windows / Linux マシンに同居できない。
4. **Windows 未検証**: Windows ユーザーが手元で気軽に試せない。

`m3pod` はこれらの課題を **Rootless Podman による「1 スレッド＝1 使い捨てワーカーコンテナ」** で解決しつつ、**M3 Code** を中心とした日常のエージェント開発に組み込めるように設計します。

---

## 2. 全体アーキテクチャ

```text
手元の PC（M3 Code / ターミナル / ブラウザ）
  │
  │ ローカル CLI または Tailscale（HTTPS / SSH）
  ▼
ホスト（Linux / WSL2 Ubuntu / Windows Podman Machine）
  ├─ m3pod CLI（MVP） / 将来: 常駐コントロール面（Quadlet / Manager / Git Broker）
  └─ Rootless Podman
      ├─ Worker A（Ubuntu + bash + 独立 /workspace + Xvfb/noVNC）
      ├─ Worker B（別タスク・別画面・干渉ゼロ）
      └─ Worker C（GUI OFF の軽量ビルド・テスト専用）
```

### 構成の段階的拡張
- **MVP（現在）**: `m3pod` CLI 単体で 1 スレッド＝1 コンテナを作成・操作・画面配信・チェックポイント・リセット・破棄。
- **Phase 2**: Tailscale Serve 連携の画面ルーター（`/sessions/<name>/` 集約）＋ Linux 本番向け Quadlet 化。
- **Phase 3**: ホスト側 Git Credential Broker（GitHub App 短命トークン・許可ブランチ限定 push・`main` 直 push / force push 禁止）。
- **Phase 4**: M3 Code の Linked environments 連携・エージェント自動ディスパッチ。

---

## 3. セキュリティ境界（破壊半径の最小化）

| 項目 | MVP での仕様 | 意図 |
|---|---|---|
| 実行権限 | Rootless Podman ＋ コンテナ内非 root (`agent`) | ホスト側への権限昇格を防止 |
| ホストのホーム・SSH 鍵 | **マウント禁止** | 個人ファイル・長期秘密鍵の漏洩防止 |
| Podman / Docker ソケット | **マウント禁止** | コンテナ脱出・他ワーカー破壊を防止 |
| リソース上限 | `--cpus 2` / `--memory 4g` / `--pids-limit 512`（設定変更可） | 暴走ビルド・フォークボムでホストが落ちるのを防止 |
| 一時領域 | `--tmpfs /tmp:rw,size=1g` / `--shm-size 1g` | ディスク圧迫防止＋Chromium 安定化 |
| ポート公開 | **`127.0.0.1:<port>:6080` 限定** | VNC / noVNC の LAN 露出を防止 |
| GitHub 認証 | MVP は読み取り専用 HTTPS clone または作業時のみ限定トークン | 将来はホスト側 Git Broker に完全移管 |

> [!IMPORTANT]
> Rootless Podman でもホストカーネルは共有します。未知の悪性コード解析や特権操作（Docker-in-Docker 等）が必要なタスクはコンテナで無理に抱えず、使い捨て VM（Proxmox 等）へ分離します。

---

## 4. 状態の 3 層分離とロールバック

`podman commit` だけではマウントされた作業ボリュームを巻き戻せないため、状態を 3 層に分けます。

1. **OS・開発ツール層**: バージョン固定の OCI イメージ（`m3pod-worker:latest`）
   - 壊れたら `m3pod reset <name>` でコンテナだけ即再生成（作業ファイルは維持）。
2. **作業ファイル層**: ワーカー専用の名前付きボリューム（`m3pod-ws-<name>` → `/workspace`）
   - Windows Podman でも NTFS を直接触らず WSL2 の Linux FS 上で高速動作。
   - `m3pod checkpoint <name>` で `.tar.gz` をホスト側（`~/.local/share/m3pod/checkpoints/<name>/`）へ保存し、`m3pod restore <name> <cp>` で未コミット差分ごと復元。
   - 将来的に Btrfs / ZFS 環境では瞬時スナップショットへ差し替え可能。
3. **キャッシュ・一時層**: コンテナ内またはプロジェクト別キャッシュボリューム（全ワーカー共有書き込みは避け、汚染伝播を防止）。

---

## 5. オンデマンド仮想画面（GUI / ブラウザ確認）

- **採用スタック（MVP）**: `Xvfb` + `Openbox` + `x11vnc` + `websockify (noVNC)`
- 各コンテナは X11 ソケットとプロセス空間が独立しているため、全ワーカーで `DISPLAY=:99` を衝突なく使用可能。
- デフォルトは **GUI OFF** で起動し、ブラウザ確認やスクショ取得が必要なときだけ `m3pod display start <name>` を実行する。
- 閲覧 URL はホストの `127.0.0.1:<動的ポート>/vnc.html` にバインド。外部端末やスマホから見る場合は、ホスト側の `tailscale serve --bg http://127.0.0.1:<port>` で Tailnet HTTPS 経由に限定する（Tailscale Funnel は使わない）。

---

## 6. Windows Podman / Linux / ARM64 対応方針

- **マルチアーチ**: `Containerfile` は `linux/amd64` と `linux/arm64` の両方でビルド可能な標準パッケージ構成を採用。
- **Windows Podman**:
  - `podman machine`（WSL2 バックエンド）または WSL2 Ubuntu 内の Podman でそのまま動作。
  - 作業領域は必ず Podman 名前付きボリュームを使い、NTFS の bind mount による I/O 劣化を回避。
  - `m3pod doctor` で Podman の稼働状態・メモリ割り当て・CLI バージョンを事前チェック。

---

## 7. M3 Code との連携方針

M3 Code をメイン環境として使う前提で、以下の順で自然に統合します。

1. **MVP（今ここ）**: M3 Code の通常スレッドからローカル CLI（`m3pod create / exec / display / reset`）を呼び出して、重いビルド・並列検証・ブラウザ確認をコンテナへ逃がす。
2. **次フェーズ**: M3 Code の **Linked environments** 経由で、常駐 Linux ホスト（Proxmox / ECLIPSE / Aslan 等）上の `m3pod` に直接スレッドを委譲できるアダプターを検証・実装する。
