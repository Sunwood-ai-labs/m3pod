---
name: m3pod
description: M3 Code や Codex で m3pod のスレッド別 Podman ワーカーを操作するとき、開発サーバーをプレビューするとき、または Git Broker 経由で push するときに使う。
---

# m3pod

ホストで `m3pod doctor` を実行し、対象のスレッド ID を確認する。以下の `thread-01` をその ID に置き換える。

```bash
m3pod thread attach thread-01 --preview-port 3000
m3pod thread exec thread-01 -- pwd
```

- プレビュー不要なら `--preview-port` を省く。必要ならワーカー内でアプリを `0.0.0.0:3000` に起動し、ホストで attach の出力にある URL を開いて内容を確認する。
- MCP は stdio（`m3pod mcp`）と Streamable HTTP（`m3pod mcp --http`）に対応。HTTP では接続先に `/mcp` を指定し、Bearer トークンを設定する。接続後にツール一覧で `m3pod_thread_list` を確認する。

## Git Broker で変更を送る

push を依頼された場合だけ、`m3pod thread ls` で対象ワーカー名を調べ、ブランチ、送信先を確認する。次の変数には確認した実値を使う。ワーカーに秘密鍵をコピーしない。

```bash
m3pod git push "$worker" --branch "$branch" --remote "$remote" --dry-run
```

許可されたブランチと送信先が依頼に一致したら `m3pod git push "$worker" --branch "$branch" --remote "$remote"` を実行し、リモートのコミットを照合する。

## 終了

必要な変更が保存され、実行中の作業がないことを確認してから `m3pod thread detach thread-01` でコンテナを削除する。作業ボリュームは既定で残る。
