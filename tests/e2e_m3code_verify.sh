#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
M3="python3 ${SCRIPT_DIR}/../m3pod.py"
TMP_ROOT="$(mktemp -d /tmp/m3pod-m3code-e2e.XXXXXX)"
export M3POD_HOME="${TMP_ROOT}/state"
TID="m3code-thread-demo-01"

cleanup() {
    ${M3} thread detach "${TID}" --purge-volume >/dev/null 2>&1 || true
    rm -rf "${TMP_ROOT}"
}
trap cleanup EXIT

echo "=== 1. Attach thread with preview port 8080 ==="
ATTACH_JSON="$(${M3} thread attach "${TID}" --preview-port 8080 --json)"
echo "${ATTACH_JSON}"
WORKER="$(echo "${ATTACH_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["worker"])')"
PREVIEW_URL="$(echo "${ATTACH_JSON}" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["preview_urls"]["8080"])')"
echo "worker=${WORKER} preview_url=${PREVIEW_URL}"

echo "=== 2. Idempotent re-attach ==="
ATTACH2_JSON="$(${M3} thread attach "${TID}" --preview-port 8080 --json)"
WORKER2="$(echo "${ATTACH2_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["worker"])')"
test "${WORKER}" = "${WORKER2}"

echo "=== 3. Start preview web server inside worker and verify host loopback access ==="
${M3} thread exec "${TID}" -- bash -lc '
mkdir -p /workspace/web
echo "HELLO_FROM_M3POD_PREVIEW" > /workspace/web/index.txt
nohup python3 -m http.server 8080 --bind 0.0.0.0 -d /workspace/web >/tmp/preview.log 2>&1 </dev/null &
sleep 0.6
'
BODY="$(curl -fsS "${PREVIEW_URL}/index.txt" | tr -d '\r\n')"
echo "Preview response: ${BODY}"
test "${BODY}" = "HELLO_FROM_M3POD_PREVIEW"

echo "=== 4. Verify stdio MCP server (initialize + tools/list + m3pod_thread_list) ==="
MCP_OUT="$(printf '%s\n%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"m3pod_thread_list","arguments":{}}}' \
  | ${M3} mcp)"
echo "${MCP_OUT}"
echo "${MCP_OUT}" | grep -q '"m3pod_thread_attach"'
echo "${MCP_OUT}" | grep -q "${TID}"

echo "=== 5. Detach & cleanup ==="
cleanup
trap - EXIT
echo "M3CODE_BRIDGE_E2E_PASSED"
