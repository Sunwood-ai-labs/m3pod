# m3pod

**1スレッド＝1使い捨てコンテナで動かす、M3 Code 向け Podman エージェントワーカー環境**

`t3os` の「AI エージェントが引っかからずに動く専用 Linux 環境＋スレッドごとの独立仮想画面」という発想を、Rootless Podman コンテナに落とし込んだプロジェクトです。  
**M3 Code** を中心に、Claude Code / Codex / Antigravity などのコーディングエージェントと組み合わせて使うことを前提にしています。

> [!NOTE]
> 現在は **MVP（CLI 単体版）** です。まずは `m3pod create / exec / display / checkpoint / reset / restore / destroy` の最小ループを確実に動かす構成に絞っています。

---

## 本家 `t3os` との違い（X リプ欄の課題への回答）

| 観点 | 本家 `t3os` | `m3pod`（Podman 版） |
|---|---|---|
| 導入単位 | 余った PC のディスクを丸ごと消去（専用 OS） | **既存 Linux / WSL2 / Windows Podman に無破壊導入** |
| 隔離単位 | PC 1 台まるごと | **1 スレッド（タスク）＝1 Rootless コンテナ** |
| 破壊半径 | パスワードなし `sudo`＋SSH 鍵プリロード＋ロールバック不可 | **ホストホーム/SSH鍵/ソケット非マウント＋`reset` / `restore` で即復旧** |
| アーキテクチャ | x86_64 専用（ARM64 非対応） | **マルチアーチ対応（`linux/amd64` + `linux/arm64`）** |
| 仮想画面 | スレッドごとに VNC 生成 | **必要なときだけ `Xvfb + Openbox + x11vnc + noVNC` を起動（`127.0.0.1` 限定公開）** |
| Windows 対応 | 未検証 | **WSL2 / Windows Podman Machine 対応（作業領域は Linux ボリュームで高速動作）** |

詳細なアーキテクチャ・ロードマップ・リリース計画は [docs/DESIGN.md](docs/DESIGN.md)・[docs/ROADMAP.md](docs/ROADMAP.md)・[docs/RELEASE_PLAN.md](docs/RELEASE_PLAN.md) を参照してください。

---

## クイックスタート

### 前提
- Python 3.10 以上（標準ライブラリのみ・追加 pip パッケージ不要）
- Podman（Linux Rootless Podman / WSL2 Ubuntu / Windows Podman Machine / macOS Podman Machine）

### 1. 環境チェック＆イメージビルド
```bash
# Linux / WSL2 / macOS
./bin/m3pod doctor
./bin/m3pod build

# Windows (PowerShell)
.\bin\m3pod.cmd doctor
.\bin\m3pod.cmd build
```

### 2. ワーカーの作成とエージェント起動
```bash
# タスクごとの独立ワーカーを作成（必要なら --repo で clone）
m3pod create frontend --repo https://github.com/org/app.git --branch feat/ui

# コンテナ内で bash またはエージェントを起動
m3pod shell frontend
m3pod exec frontend -- bash -lc "ls -la /workspace"
```

### 3. オンデマンド仮想画面（ブラウザ / UI 確認）
```bash
# 必要なときだけ仮想画面（Xvfb + Openbox + x11vnc + noVNC）を起動
m3pod display start frontend

# 表示された http://127.0.0.1:<port>/vnc.html を開く
# （Tailnet 経由で見る場合は出力される tailscale serve コマンドを実行）

# 画面を止める
m3pod display stop frontend
```

### 4. チェックポイント・即リセット・ロールバック
```bash
# 未コミット変更を含めて作業ボリュームを保存
m3pod checkpoint frontend --name before-refactor

# OS 層だけ作り直し（/workspace の作業ファイルは保持）
m3pod reset frontend

# 保存したチェックポイントへ復元
m3pod restore frontend before-refactor

# ワーカーを破棄（デフォルトでチェックポイントは残る）
m3pod destroy frontend
```

---

## ディレクトリ構成

```text
m3pod/
├── Containerfile          # Ubuntu + bash + 開発ツール + Xvfb/Openbox/x11vnc/noVNC
├── m3pod.py               # CLI 本体（Python 3 標準ライブラリのみ）
├── bin/
│   ├── m3pod              # Linux / WSL2 / macOS ラッパー
│   └── m3pod.cmd          # Windows ラッパー
├── worker/
│   ├── entrypoint.sh      # コンテナ常駐エントリ
│   ├── display-start.sh   # オンデマンド仮想画面起動
│   └── display-stop.sh    # オンデマンド仮想画面停止
├── docs/
│   └── DESIGN.md          # 詳細設計書（セキュリティ境界・M3 Code 連携計画）
└── tests/
    └── test_m3pod_cli.py  # Podman 不要の単体テスト
```

## テスト実行（Podman 不要）
```bash
python -m unittest discover -s tests -v
```
