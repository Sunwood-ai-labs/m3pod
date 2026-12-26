#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
M3="python3 ${SCRIPT_DIR}/../m3pod.py"
TMP_ROOT="$(mktemp -d /tmp/m3pod-git-e2e.XXXXXX)"
REMOTE_REPO="${TMP_ROOT}/remote.git"
export M3POD_HOME="${TMP_ROOT}/state"

cleanup() {
    ${M3} destroy broker-qa --purge-volume >/dev/null 2>&1 || true
    rm -rf "${TMP_ROOT}"
}
trap cleanup EXIT

echo "=== 1. Prepare clean host-side bare remote and isolated worker ==="
git init --bare "${REMOTE_REPO}" >/dev/null
${M3} create broker-qa
${M3} exec broker-qa -- bash -lc '
set -euo pipefail
mkdir -p /workspace/repo
cd /workspace/repo
git init -b main
git config user.email "agent@m3pod.local"
git config user.name "m3pod Agent"
echo "initial" > README.txt
git add README.txt
git commit -m "init"
git checkout -b feat/broker-demo
echo "from isolated worker" > feature.txt
git add feature.txt
git commit -m "feat: add feature from worker"
git rev-parse HEAD > /tmp/expected_sha.txt
'
EXPECTED_SHA="$(${M3} exec broker-qa -- cat /tmp/expected_sha.txt | tr -d '\r\n')"
echo "Expected commit SHA: ${EXPECTED_SHA}"

echo "=== 2. Verify policy denials (main and +force refspec) ==="
if ${M3} git push broker-qa --branch main --remote "${REMOTE_REPO}"; then
    echo "ERROR: main push should have been denied!" >&2
    exit 1
fi
if ${M3} git push broker-qa --branch +feat/broker-demo --remote "${REMOTE_REPO}"; then
    echo "ERROR: force refspec should have been denied!" >&2
    exit 1
fi
echo "Policy denials confirmed: OK"

echo "=== 3. Verify dry-run push ==="
${M3} git push broker-qa --branch feat/broker-demo --remote "${REMOTE_REPO}" --dry-run
if git -C "${REMOTE_REPO}" rev-parse --verify refs/heads/feat/broker-demo >/dev/null 2>&1; then
    echo "ERROR: dry-run should not have pushed!" >&2
    exit 1
fi

echo "=== 4. Verify real host-brokered push ==="
${M3} git push broker-qa --branch feat/broker-demo --remote "${REMOTE_REPO}"
PUSHED_SHA="$(git -C "${REMOTE_REPO}" rev-parse refs/heads/feat/broker-demo)"
echo "Remote SHA: ${PUSHED_SHA}"
test "${PUSHED_SHA}" = "${EXPECTED_SHA}"

echo "=== 5. Verify audit log ==="
AUDIT_OUT="$(${M3} git audit --limit 10)"
echo "${AUDIT_OUT}"
echo "${AUDIT_OUT}" | grep -q "denied"
echo "${AUDIT_OUT}" | grep -q "dry_run"
echo "${AUDIT_OUT}" | grep -q "pushed"

echo "=== 6. Cleanup ==="
cleanup
trap - EXIT
echo "GIT_BROKER_E2E_PASSED"
