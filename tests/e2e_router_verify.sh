#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
M3="python3 ${SCRIPT_DIR}/../m3pod.py"
PORT=18443
TOKEN="e2e-router-secret"
ROUTER_PID=""

cleanup() {
    if [ -n "${ROUTER_PID}" ] && kill -0 "${ROUTER_PID}" 2>/dev/null; then
        kill "${ROUTER_PID}" 2>/dev/null || true
    fi
    ${M3} destroy demo-a --purge-volume >/dev/null 2>&1 || true
    ${M3} destroy demo-b --purge-volume >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "=== 1. Start 2 workers with virtual displays ==="
${M3} create demo-a
${M3} create demo-b
${M3} display start demo-a
${M3} display start demo-b

echo "=== 2. Start m3pod router ==="
${M3} router --port "${PORT}" --token "${TOKEN}" >/tmp/m3pod-router-e2e.log 2>&1 &
ROUTER_PID=$!
sleep 1

echo "=== 3. Verify auth (401) and Origin check (403) ==="
CODE_UNAUTH="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/")"
CODE_BAD_ORIGIN="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${TOKEN}" -H "Origin: https://evil.example" "http://127.0.0.1:${PORT}/")"
echo "unauth=${CODE_UNAUTH} bad_origin=${CODE_BAD_ORIGIN}"
test "${CODE_UNAUTH}" = "401"
test "${CODE_BAD_ORIGIN}" = "403"

echo "=== 4. Verify dashboard (/), JSON API (/api/sessions), and proxied noVNC ==="
DASH="$(curl -s -H "Authorization: Bearer ${TOKEN}" "http://127.0.0.1:${PORT}/")"
echo "${DASH}" | grep -q "demo-a"
echo "${DASH}" | grep -q "demo-b"
echo "dashboard contains demo-a and demo-b: OK"

API_JSON="$(curl -s -H "Authorization: Bearer ${TOKEN}" "http://127.0.0.1:${PORT}/api/sessions")"
echo "api_sessions=${API_JSON}"
echo "${API_JSON}" | grep -q '"demo-a"'
echo "${API_JSON}" | grep -q '"demo-b"'

CODE_A="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${TOKEN}" "http://127.0.0.1:${PORT}/sessions/demo-a/vnc.html")"
CODE_B="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${TOKEN}" "http://127.0.0.1:${PORT}/sessions/demo-b/vnc.html")"
CODE_404="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${TOKEN}" "http://127.0.0.1:${PORT}/sessions/missing/vnc.html")"
echo "proxied noVNC: demo-a=${CODE_A} demo-b=${CODE_B} missing=${CODE_404}"
test "${CODE_A}" = "200"
test "${CODE_B}" = "200"
test "${CODE_404}" = "404"

echo "=== 5. Cleanup ==="
cleanup
trap - EXIT
echo "ROUTER_E2E_PASSED"
