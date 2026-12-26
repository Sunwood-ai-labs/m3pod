# m3pod の開発に参加する

1. リポジトリをフォークしてクローンし、最新の `main` から作業ブランチを作成します。
2. CI と同じ Python 3.12 を用意し、リポジトリのルートで `python m3pod.py --help` を実行します。
3. 変更に合わせてテストを追加し、次のコマンドで単体テストを実行します。

```sh
python -m unittest discover -s tests -v
```

## ワーカーの動作を確認する

コンテナ、仮想画面、保存・復元を変更した場合は、Linux または WSL2 で Rootless Podman、Bash、Python 3、curl を用意します。

**専用のテスト環境で実行してください。** E2E スクリプトは終了時に `demo-a` と `demo-b` のワーカー、ボリューム、チェックポイントを削除します。既存の同名データも対象です。

```sh
python3 m3pod.py doctor
python3 m3pod.py build
bash tests/e2e_verify.sh
```

## プルリクエスト

- 1 件につき目的を 1 つに絞り、変更理由、関連 Issue、確認した環境と結果を書いてください。未実施のテストには理由を添えてください。
- CLI の使い方が変わる場合は README の実行例も更新してください。
- ログから認証情報や個人情報を除いてください。脆弱性は [非公開の報告手順](SECURITY.md) に従ってください。
