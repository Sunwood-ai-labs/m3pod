![m3pod v0.1.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.1.0-header.png)

## ハイライト

m3pod v0.1.0 は、M3 Code のスレッドごとに Linux ワーカーを作れる初の CLI リリースです。既存の Linux や WSL2 上で、複数のタスクを別々の作業ディレクトリと仮想画面で進められます。

環境だけを作り直したいときは **`reset`** で作業ファイルを残せます。ファイルの変更も取り消したいときは、事前に **`checkpoint`** で保存しておいた内容を **`restore`** で復元できます。

## 主な機能

- **ワーカーの作成と操作** — `create --repo` でリポジトリをクローンし、`exec` や `shell` で作業できます。CPU、メモリ、プロセス数の上限をワーカーごとに指定できます。
- **仮想画面** — `display start` で Xvfb、Openbox、x11vnc、noVNC を起動します。ブラウザからローカルのデスクトップを確認できます。
- **作業の保存** — 未コミットの変更を含む `/workspace` をホストに保存できます。`checkpoints` で保存済みの一覧を確認できます。
- **Windows からの操作** — `bin\m3pod.cmd` は Windows 側の Podman を優先し、見つからない場合は利用可能な指定先の WSL2 に自動で処理を渡します。

## 実機での E2E 検証結果

WSL2 上の Podman 4.9.3 で、1.04 GB のワーカーイメージを使って検証しました。[E2E スクリプト](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.1.0/tests/e2e_verify.sh)の全項目が通過しました。

| 検証項目 | 確認した結果 |
|---|---|
| 2 ワーカーの並列実行 | 同じパスに異なる内容を書き込み、それぞれの内容を保持 |
| 仮想画面 | 両ワーカーの noVNC が HTTP 200 を返し、画面キャプチャにも成功 |
| checkpoint / restore | 削除したファイルが復元され、保存後に追加したファイルが消えることを確認 |
| reset | `/workspace` のファイルを保持し、OS 層に追加したファイルを削除 |

## 既知の制限

- v0.1.0 は単体 CLI です。M3 Code のスレッドとワーカーの対応は手動で管理します。Chromium、Playwright、エージェント CLI は同梱していません。
- 保存対象は `/workspace` です。実行中のプロセスや仮想画面の状態は復元できません。`restore` は現在の作業ファイルを削除してからアーカイブを展開します。
- ワーカーは Linux カーネルを共有します。noVNC はループバックに限定し、VNC パスワードは任意です。
- 今回の実機検証は WSL2 上で行いました。ほかの OS や CPU アーキテクチャでの動作は、この検証の対象外です。

## 次のリリース v0.2.0

Chromium と Playwright の同梱、Claude Code / Codex CLI の選択導入、日本語フォントのビルドオプション、SIGTERM 受信時の停止処理の改善を予定しています。ワーカー内でエージェントが Web アプリを起動し、ブラウザで描画を確認して修正するまでの流れを検証します。

[クイックスタート](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.1.0/README.md#クイックスタート) · [リリース計画](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.1.0/docs/RELEASE_PLAN.md)
