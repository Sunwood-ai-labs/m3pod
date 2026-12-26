[English](README.md) | 日本語

![m3pod v1.0.0 Header](docs/assets/release-v1.0.0-header.png)

# m3pod

[![CI](https://github.com/Sunwood-ai-labs/m3pod/actions/workflows/ci.yml/badge.svg)](https://github.com/Sunwood-ai-labs/m3pod/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Sunwood-ai-labs/m3pod)](https://github.com/Sunwood-ai-labs/m3pod/releases/latest)
[![License MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](https://www.python.org/downloads/)

**M3 Code のスレッドごとに、独立した Linux 作業環境を用意する CLI です。** Rootless Podman でワーカーを作り、必要なときだけブラウザから仮想画面を開けます。

たとえば、同じリポジトリで UI の修正とテストの更新を並行して進めるときは、ワーカーを2つ作ります。各ワーカーは専用の `/workspace` を持ち、片方の環境を作り直しても、もう片方の作業を続けられます。`m3pod thread attach` でスレッドごとにワーカーを割り当てられます。

## t3os との違い

m3pod は、t3os の専用 Linux 環境とスレッド別の仮想画面という発想を、既存の開発マシンで使えるようにしました。

| 観点 | t3os の設計 | m3pod の設計 |
|---|---|---|
| 導入先 | 専用マシンに OS をインストール | 既存の Linux や WSL2 上でイメージをビルド |
| 作業環境 | エージェント用のホスト OS | スレッドごとにコンテナと作業ボリュームを用意 |
| 仮想画面 | スレッドごとに VNC 画面を用意 | ワーカーごとに必要なときだけ noVNC を起動 |
| 環境の管理 | ホスト OS 単位 | ワーカー単位で OS 層の再作成と作業ファイルの復元を選択 |

## クイックスタート

Git、Python 3.10 以上、Podman を用意してください。CLI は Python 標準ライブラリだけで動きます。初回ビルドにはインターネット接続が必要です。

ブラウザテストや AI エージェントを使う場合は、以下のビルド手順で `bash bin/m3pod build --playwright --agents --cjk-fonts` を実行します。Windows では `.\bin\m3pod.cmd build` に同じオプションを付けます。Playwright、Claude Code と Codex CLI、日中韓フォントのうち、必要なものだけを選べます。

### Linux / WSL2

Linux または WSL2 の Bash で実行します。`doctor` の出力で `rootless=True` を確認してからビルドしてください。

```bash
git clone https://github.com/Sunwood-ai-labs/m3pod.git
cd m3pod
bash bin/m3pod doctor
bash bin/m3pod build
bash bin/m3pod create demo
bash bin/m3pod stats
bash bin/m3pod info demo
bash bin/m3pod exec demo -- id
bash bin/m3pod display start demo
```

`id` に `agent` が表示されます。続いて表示される `http://127.0.0.1:<port>/vnc.html` をブラウザで開くと、ワーカーのデスクトップを確認できます。

### Windows / PowerShell

`bin\m3pod.cmd` は Windows の PATH に `podman` があれば Windows の Python を使います。見つからない場合は指定した WSL2 ディストリビューションを確認し、利用できればその中の `python3` と Podman に処理を渡します。どちらも見つからない場合は Windows の Python に戻ります。

以下は WSL2 の Ubuntu に Python と Podman を導入済みで、Windows 側に `podman` がない場合の例です。`Ubuntu` は `wsl -l -v` に表示される名前に合わせてください。

```powershell
git clone https://github.com/Sunwood-ai-labs/m3pod.git
cd m3pod
$env:M3POD_WSL_DISTRO = "Ubuntu"
$env:M3POD_WSL_HOME = "/tmp/m3pod-demo"
.\bin\m3pod.cmd doctor
.\bin\m3pod.cmd build
.\bin\m3pod.cmd create demo
.\bin\m3pod.cmd stats
.\bin\m3pod.cmd info demo
.\bin\m3pod.cmd display start demo
```

既定値は `M3POD_WSL_DISTRO=m3pod`、`M3POD_WSL_HOME=/mnt/g/m3pod/data` です。上の例では一時領域を使います。チェックポイントを残す場合は、書き込み可能な永続ディレクトリを指定してください。

### ファイルを保存して復元する

Windows では以下の `bash bin/m3pod` を `.\bin\m3pod.cmd` に置き換えます。`restore` は現在の `/workspace` を空にしてから展開するため、必要な変更は先に保存してください。

```bash
bash bin/m3pod display stop demo
bash bin/m3pod exec demo -- touch /workspace/example.txt
bash bin/m3pod checkpoint demo --name before
bash bin/m3pod exec demo -- rm /workspace/example.txt
bash bin/m3pod restore demo before
bash bin/m3pod reset demo
bash bin/m3pod exec demo -- ls /workspace/example.txt
bash bin/m3pod destroy demo
```

`ls` で復元したファイルが見えれば、OS 層を作り直しても作業ファイルが残ることを確認できます。`destroy` は既定で作業ボリュームを残します。削除も必要な場合は、最後の行で `destroy demo --purge-volume` を使ってください。

### ワーカーを整理する

作業後に `bash bin/m3pod prune` を実行すると、停止中の m3pod ワーカーと、Podman の dangling イメージ（タグがなく、コンテナから参照されていないイメージ）を削除し、ディスク使用量を表示します。**確認なしで削除され、イメージは m3pod 以外のものも対象です。** 先に `bash bin/m3pod ls` と `podman images --filter dangling=true` で対象を確認してください。

## Linux 本番導入

Rootless Podman、Quadlet、systemd のユーザーサービスが使える Linux ホストで、リポジトリのルートから一般ユーザーとして実行します。

```bash
./install.sh
systemctl --user daemon-reload
systemctl --user enable --now m3pod-router m3pod-mcp
systemctl --user status m3pod-router m3pod-mcp
```

ルーターと MCP サーバーは systemd のユーザーサービスとして管理します。コンテナを systemd で管理する場合は、`quadlet/` の定義を確認し、ユーザー用の `~/.config/containers/systemd/` に配置してから `systemctl --user daemon-reload` を実行します。

GHCR のイメージを使う場合は、次のようにバージョンを固定できます。Podman がホストに合う `linux/amd64` または `linux/arm64` を選びます。

```bash
image=ghcr.io/sunwood-ai-labs/m3pod-worker:v1.0.0
podman pull "$image"
bash bin/m3pod create demo-v1 --image "$image"
```

撤去するときは、導入時と同じユーザーで `./uninstall.sh` を実行します。ワーカーのデータは残ります。

## スマホ・PC からワーカーの画面を切り替える

ホストと閲覧端末を同じ Tailnet に接続します。以下はビルド済みのホストで、新しいワーカーを2つ起動する例です。既存のワーカーを使う場合は `create` を省き、名前を読み替えてください。

```bash
bash bin/m3pod create feat-ui
bash bin/m3pod create test-api
bash bin/m3pod display start feat-ui
bash bin/m3pod display start test-api
bash bin/m3pod router --port 18443
```

ルーターを起動したまま、別の端末でホストの転送設定を確認します。既存の Serve 設定がある場合は、同じ HTTPS ポートの割り当てに注意してください。

```bash
tailscale serve status
tailscale serve http://127.0.0.1:18443
```

1. スマホまたは PC で Tailscale を有効にします。初回は Serve が表示した HTTPS URL にルーターのトークンを付け、`https://<host>.<tailnet>.ts.net/?token=<TOKEN>` を開きます。トークン付き URL は共有しないでください。
2. 認証後は同じブラウザで `/sessions/` を開き、一覧から `feat-ui` を選びます。ブックマークにはトークンを含めず、`https://<host>.<tailnet>.ts.net/sessions/` を使います。画面のパスは `/sessions/feat-ui/vnc.html` です。
3. 一覧に戻って `test-api` を選ぶと、同じホスト名で別の画面を開けます。閲覧を終えたら Serve とルーターをそれぞれ Ctrl+C で停止します。

Tailnet 経由で使うときは認証を有効に保ち、Funnel は使わないでください。ルーターのトークンと、各ワーカーに設定する VNC パスワードは別のものです。

## M3 Code のスレッドにワーカーを割り当てる

以下では `m3pod` が PATH にあるものとします。`thread-01` は実際のスレッド ID に置き換えてください。

```bash
m3pod thread attach thread-01 --preview-port 3000
m3pod thread exec thread-01 -- pwd
```

`--preview-port 3000` はワーカー側のポートです。開発サーバーは別途ワーカー内で `0.0.0.0:3000` を指定して起動します。ホストでは `attach` が返した URL（例 `http://127.0.0.1:41230`）を開いてください。

作業を保存し、プレビューが不要になったら `m3pod thread detach thread-01` でコンテナを削除します。作業ボリュームは既定で残ります。

### MCP サーバーを登録する

#### ローカル接続（stdio）

`m3pod mcp` は標準入出力（stdio）でクライアントと通信します。M3 Code の MCP 設定例です。PATH に `m3pod` がない場合は `command` に実行ファイルの絶対パスを指定してください。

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

#### リモート接続（Streamable HTTP）

ホストで Streamable HTTP サーバーを起動します。

```bash
m3pod mcp --http --port 18444
```

トークンを指定する場合は起動時に `--token "$MCP_TOKEN"` を追加します。別のターミナルで Tailscale Serve を設定します。すでに noVNC ルーターが同じ HTTPS ポートを使っている場合は、MCP 用に別の HTTPS ポートを選んでください。

```bash
tailscale serve --bg http://127.0.0.1:18444
```

同じ Tailnet の端末で、M3 Code の MCP 接続先に Serve が表示した HTTPS URL の末尾に `/mcp` を付けた URL（例 `https://<host>.<tailnet>.ts.net/mcp`）を指定します。`POST /mcp` のリクエストには `Authorization: Bearer <token>` を設定し、`<token>` をサーバーのトークンに置き換えてください。接続後はツール一覧に `m3pod_thread_list` があることを確認します。

#### スキルの登録

[M3 Code / Codex 用スキル](skills/m3pod/SKILL.md) は `skills/m3pod` ディレクトリごとスキルの検索先にコピーしてください。

## Git Broker でワーカーのブランチを push する

ワーカーに SSH 鍵を渡さずに、ホストの Git 認証で push できます。例では、稼働中の `feat-ui` の `/workspace/repo` にある `feat/login` ブランチに変更をコミット済みとします。ホストで書き込み権限のあるリモート URL に置き換えて実行してください。

```bash
remote=git@github.com:example/app.git
bash bin/m3pod git push feat-ui --branch feat/login --remote "$remote"
bash bin/m3pod git audit --limit 10
```

Git Broker はブランチ名を確認し、ワーカーから `git bundle` でコミットを取り出します。ホストの一時リポジトリから同名のリモートブランチへ送るため、未コミットの変更は含まれません。

- 既定で許可する接頭辞は `m3pod/`、`feat/`、`fix/`、`agent/` です。`--allow-prefix` で接頭辞を、`--allow-repo` で送信先 URL を指定できます。
- `main`、`master`、`release/*` への push と force push は拒否します。この制限は Git Broker 経由の操作に適用されます。
- `m3pod git audit` はホストの状態ディレクトリ内の `audit/git_broker.jsonl` から、既定で直近 20 件を表示します。

## セキュリティ境界

- Rootless Podman を推奨します。`doctor` は実行状態を表示します。標準イメージでは非 root の `agent` として動作し、起動時に `no-new-privileges` を指定します。
- ホストのホーム、SSH 鍵、Podman ソケットは既定でマウントしません。外向きの通信は遮断していません。ワーカーへ渡した秘密情報や `/workspace` 内のファイルは、実行するコードから読み取れます。
- noVNC の公開先は `127.0.0.1` です。VNC パスワードは任意です。共有ホストでは同じマシンの利用者からの接続にも注意してください。
- チェックポイントは未コミットのファイルを含む `.tar.gz` です。保存先のアクセス権を制限し、信頼できるアーカイブだけを復元してください。
- コンテナは Linux カーネルを共有します。未知の悪性コードの解析には、使い捨て VM など別の隔離環境を使ってください。

## コマンド一覧

`bash bin/m3pod` または `.\bin\m3pod.cmd` に続けて指定します。各コマンドのオプションは `--help` で確認できます。

| 引数 | 動作 |
|---|---|
| `--version` | CLI のバージョンを表示 |
| `doctor` | Podman の接続状態、アーキテクチャ、Rootless 設定を確認 |
| `build [--playwright] [--agents] [--cjk-fonts]` | ワーカーイメージをビルド。Playwright、Claude Code と Codex CLI、日中韓フォントを個別に追加可能 |
| `create NAME [--repo URL] [--branch BRANCH]` | ワーカーを作成。URL 指定時は `/workspace/repo` にクローン |
| `ls` | ワーカーを一覧表示 |
| `stats` | 稼働中のワーカーの CPU・メモリ使用量やプロセス数を表示 |
| `info NAME` | 指定したワーカーの詳細を表示 |
| `prune` | 停止中の管理対象コンテナと Podman 全体の dangling イメージを確認なしで削除 |
| `exec NAME -- COMMAND ...` | ワーカー内でコマンドを実行 |
| `shell NAME` | 対話型 Bash を開く |
| `display start NAME` / `display status NAME` / `display stop NAME` | 仮想画面を起動、確認、停止 |
| `router [--port PORT] [--token TOKEN]` | noVNC の画面ルーターとセッション一覧を起動（既定ポート 18443） |
| `thread attach ID [--preview-port PORT]` | スレッドにワーカーを割り当て、指定したポートをホストに転送 |
| `thread exec ID -- COMMAND ...` | 対応するワーカーで実行 |
| `thread ls` | スレッドとワーカーの対応を一覧表示 |
| `thread detach ID` | コンテナを削除し、作業ボリュームは保持 |
| `mcp` | stdio MCP サーバーを起動 |
| `mcp --http --port 18444` | Streamable HTTP MCP サーバーを `/mcp` で起動 |
| `git push NAME --branch BRANCH --remote URL [--dry-run]` | ワーカーの許可ブランチをホストから push |
| `git audit [--limit N]` | Git Broker の監査履歴を表示 |
| `checkpoint NAME [--name LABEL]` | `/workspace` をホストに保存 |
| `checkpoints NAME` | 保存済みチェックポイントを一覧表示 |
| `restore NAME LABEL` | `/workspace` を保存時点の内容で置換 |
| `reset NAME` | 作業ボリュームを保持してコンテナを再作成 |
| `logs NAME [-f]` | コンテナログを表示。`-f` で追跡 |
| `destroy NAME [--purge-volume]` | コンテナを削除。指定時は作業ボリュームも削除 |

## リポジトリ構成

```text
m3pod/
├── bin/                       CLI の起動スクリプト
├── m3pod.py                   CLI 本体
├── thread_bridge.py           スレッドとワーカーの対応管理、プレビューポート転送
├── mcp_server.py              stdio / Streamable HTTP MCP サーバー
├── skills/m3pod/SKILL.md      M3 Code / Codex 用の操作手順
├── git_broker.py              ブランチの検査、ホスト側 push、監査ログ
├── router.py                  セッション一覧と noVNC への転送
├── systemd/                   ルーターと MCP のユーザーサービス
├── quadlet/                   Podman コンテナの systemd 定義
├── install.sh                 Linux 向け導入スクリプト
├── uninstall.sh               データを残して導入ファイルを撤去
├── Containerfile              ワーカーイメージの定義
├── worker/                    ワーカー内で使うスクリプト
├── docs/assets/               リリースヘッダーの SVG と PNG
└── scripts/render_header.ps1  SVG から PNG を再生成
```

Windows の PowerShell で `.\scripts\render_header.ps1` を実行すると、Edge または Chrome で `docs/assets/release-v0.1.0-header.svg` を同名の PNG（3200×1280）に書き出します。別のファイルを使う場合は `-InputSvg` と `-OutputPng` で指定できます。

## ドキュメント

- [設計と隔離の仕組み](docs/DESIGN.md) · [ロードマップ](docs/ROADMAP.md) · [リリース計画](docs/RELEASE_PLAN.md)
- [v1.0.0 リリースノート](docs/RELEASE_NOTES_v1.0.0.md)
- [v0.5.1 リリースノート](docs/RELEASE_NOTES_v0.5.1.md) · [v0.5.0 リリースノート](docs/RELEASE_NOTES_v0.5.0.md) · [v0.4.0 リリースノート](docs/RELEASE_NOTES_v0.4.0.md) · [v0.3.0 リリースノート](docs/RELEASE_NOTES_v0.3.0.md) · [v0.2.0 リリースノート](docs/RELEASE_NOTES_v0.2.0.md) · [v0.1.0 リリースノート](docs/RELEASE_NOTES_v0.1.0.md) · [変更履歴](CHANGELOG.md)
- [セキュリティ報告](SECURITY.md) · [開発への参加](CONTRIBUTING.md) · [MIT ライセンス](LICENSE)

Podman を使わずに単体テストを実行するには、リポジトリ直下で `python3 -m unittest discover -s tests -v` を実行します。
