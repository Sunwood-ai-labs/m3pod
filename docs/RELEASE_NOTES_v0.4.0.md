![m3pod v0.4.0](https://raw.githubusercontent.com/Sunwood-ai-labs/m3pod/main/docs/assets/release-v0.4.0-header.png)

# m3pod v0.4.0 — Git Broker

Phase 4 lets you push commits from a worker using the host’s Git credentials. SSH private keys stay on the host.

## Push a branch

After committing to `feat/login` in `/workspace/repo` on the `feat-ui` worker, run these commands on the host. Replace the example remote with a URL that the host’s Git configuration can write to.

```bash
m3pod git push feat-ui --branch feat/login --remote git@github.com:example/app.git
m3pod git audit
```

Git Broker receives the approved branch’s history as a `git bundle`. It then pushes to a branch of the same name from a temporary repository on the host, using the host’s Git configuration for authentication.

## Review denied operations

By default, only branches beginning with `m3pod/`, `feat/`, `fix/`, or `agent/` are eligible. Specifying `--branch main` in the example above stops the push before transmission. The broker also blocks pushes to `master` and `release/*`, along with all force pushes.

The broker records each successful or denied operation in `audit/git_broker.jsonl` under the host’s state directory. Run `m3pod git audit --limit 5` to see the five most recent entries.

## Verification

The [Git Broker end-to-end suite](https://github.com/Sunwood-ai-labs/m3pod/blob/v0.4.0/tests/e2e_git_broker_verify.sh) and unit tests ran on a dedicated WSL2 installation on drive G with Podman 4.9.3.

- **Policy enforcement** — The broker rejected both `main` and the force refspec `+feat/broker-demo` and logged each attempt as `status=denied`.
- **Dry run and live push** — `--dry-run` left the remote unchanged and logged `status=dry_run`. The host then pushed successfully, and the remote SHA matched the worker’s commit (`GIT_BROKER_E2E_PASSED`).
- **Unit tests** — **28/28 passed** with `python -m unittest discover -s tests -v`, including non-fast-forward rejection and token masking in URLs.

## Planned for v0.5.0

Native M3 Code integration will manage worker creation and cleanup by thread and forward preview ports automatically.
