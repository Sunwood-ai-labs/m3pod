![m3pod v0.4.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.4.0-header.png)

# m3pod v0.4.0 — Git Broker

Phase 4 では、ワーカーで作ったコミットをホストから push できるようになりました。ワーカーに SSH 秘密鍵を置く必要はありません。

## ブランチを送る

ワーカー `feat-ui` の `/workspace/repo` で `feat/login` にコミットしたら、ホストで次のコマンドを実行します。送信先はホストの Git から書き込める URL に置き換えてください。

```bash
m3pod git push feat-ui --branch feat/login --remote git@github.com:example/app.git
m3pod git audit
```

Git Broker は許可したブランチの履歴を `git bundle` で受け取り、ホスト上の一時リポジトリから同名のブランチへ push します。認証に使うのはホスト側の Git 設定です。

## 拒否された操作を確認する

既定で送れるのは `m3pod/`、`feat/`、`fix/`、`agent/` で始まるブランチです。上の例で `--branch main` を指定すると、送信前に拒否されます。`master`、`release/*` への push と force push も禁止です。

ホストの状態ディレクトリにある `audit/git_broker.jsonl` に、成功や拒否を 1 件ずつ記録します。`m3pod git audit --limit 5` で直近 5 件を確認できます。

## 実機での検証結果（Gドライブ専用 WSL2 Podman 4.9.3）

[Git Broker E2E 検証スクリプト](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.4.0/tests/e2e_git_broker_verify.sh)および単体テストで以下を確認しました。

- **ポリシー拒否**: `main` ブランチおよび `+feat/broker-demo`（force refspec）の push が拒否され、監査ログへ `status=denied` として記録されることを確認
- **dry-run & 実 push**: `--dry-run` はリモート未反映で `status=dry_run`、本番 push はホスト仲介で成功しリモート SHA がワーカー内コミットと一致（`GIT_BROKER_E2E_PASSED`）
- **単体テスト**: `python -m unittest discover -s tests -v` **28/28 合格**（非 fast-forward 拒否・URL トークンマスク含む）

## 次のリリース

v0.5.0 では M3 Code とのネイティブ連携を予定しています。スレッドに合わせてワーカーを作成・整理し、プレビュー用ポートを自動転送する計画です。
