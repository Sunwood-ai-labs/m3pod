#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
M3="python3 ${SCRIPT_DIR}/../m3pod.py"

cleanup() {
    ${M3} destroy demo-a --purge-volume >/dev/null 2>&1 || true
    ${M3} destroy demo-b --purge-volume >/dev/null 2>&1 || true
    rm -rf "${HOME}/.local/share/m3pod/checkpoints/demo-a" "${HOME}/.local/share/m3pod/checkpoints/demo-b"
}
trap cleanup EXIT

echo "=== 1. Create 2 parallel workers ==="
${M3} create demo-a
${M3} create demo-b
${M3} ls

echo "=== 2. Isolation & security checks ==="
${M3} exec demo-a -- bash -lc 'id; node -v; python3 --version; uv --version; echo from-a > /workspace/hello.txt; test ! -e /var/run/podman.sock && echo NO_PODMAN_SOCK'
${M3} exec demo-b -- bash -lc 'id; echo from-b > /workspace/hello.txt; cat /workspace/hello.txt'
OUT_A="$(${M3} exec demo-a -- cat /workspace/hello.txt | tr -d '\r\n')"
echo "demo-a hello.txt = ${OUT_A}"
test "${OUT_A}" = "from-a"

echo "=== 3. Per-worker on-demand virtual display (noVNC HTTP 200 + scrot) ==="
${M3} display start demo-a
${M3} display start demo-b
sleep 1
PORT_A="$(podman port m3pod-worker-demo-a 6080/tcp | head -n1 | awk -F: '{print $NF}')"
PORT_B="$(podman port m3pod-worker-demo-b 6080/tcp | head -n1 | awk -F: '{print $NF}')"
echo "PORT_A=${PORT_A} PORT_B=${PORT_B}"
CODE_A="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT_A}/vnc.html")"
CODE_B="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT_B}/vnc.html")"
echo "noVNC HTTP codes: demo-a=${CODE_A} demo-b=${CODE_B}"
test "${CODE_A}" = "200" && test "${CODE_B}" = "200"
${M3} exec demo-a -- bash -lc 'DISPLAY=:99 scrot /tmp/shot-a.png && ls -lh /tmp/shot-a.png'
${M3} display stop demo-a
${M3} display stop demo-b

echo "=== 4. Checkpoint -> Destructive edit -> Restore ==="
${M3} checkpoint demo-a --name pre-break
${M3} checkpoints demo-a
${M3} exec demo-a -- bash -lc 'rm -f /workspace/hello.txt && echo broken > /workspace/junk.txt && ls -la /workspace'
${M3} restore demo-a pre-break
${M3} exec demo-a -- bash -lc 'cat /workspace/hello.txt && test ! -e /workspace/junk.txt && echo RESTORE_OK'

echo "=== 5. OS Reset (preserve /workspace, wipe OS layer) ==="
${M3} exec demo-a -- bash -lc 'echo os-dirty > /home/agent/os-junk.txt'
${M3} reset demo-a
${M3} exec demo-a -- bash -lc 'cat /workspace/hello.txt && test ! -e /home/agent/os-junk.txt && echo RESET_OK'

echo "=== 6. Cleanup & Disk Usage ==="
cleanup
trap - EXIT
podman system df
df -h / /mnt/c /mnt/d
echo "ALL_E2E_CHECKS_PASSED"
