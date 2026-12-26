#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
M3="python3 ${SCRIPT_DIR}/../m3pod.py"
IMAGE="${1:-m3pod-worker:full}"

cleanup() {
    ${M3} destroy qa-full --purge-volume >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "=== 1. Create full worker (${IMAGE}) ==="
${M3} create qa-full --image "${IMAGE}"

echo "=== 2. Check agent CLIs (claude / codex) ==="
${M3} exec qa-full -- bash -lc 'id; which claude; claude --version; which codex; codex --version'

echo "=== 3. Start local web app and render via Playwright Chromium ==="
${M3} exec qa-full -- bash -lc '
set -euo pipefail
mkdir -p /workspace/demo-app
cat > /workspace/demo-app/index.html <<"HTML"
<!doctype html>
<html>
  <body style="background:#090A0D;color:#F8FAFC;font-family:sans-serif;padding:40px;">
    <h1 id="title">m3pod v0.2.0 Live Render</h1>
    <p>Playwright Chromium inside isolated Podman worker</p>
  </body>
</html>
HTML

python3 -m http.server 8123 --bind 127.0.0.1 -d /workspace/demo-app >/tmp/http.log 2>&1 &
SRV_PID=$!
trap "kill ${SRV_PID} 2>/dev/null || true" EXIT
sleep 0.5

cat > /tmp/check_pw.js <<"JS"
const { chromium } = require("playwright");
(async () => {
  let mode = "sandbox";
  let browser;
  try {
    browser = await chromium.launch({ headless: true });
  } catch (err) {
    mode = "no-sandbox-fallback";
    browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  }
  const page = await browser.newPage({ viewport: { width: 800, height: 400 } });
  await page.goto("http://127.0.0.1:8123");
  const title = await page.textContent("#title");
  await page.screenshot({ path: "/tmp/pw-verify.png" });
  console.log("PLAYWRIGHT_OK mode=" + mode + " title=" + title);
  await browser.close();
})();
JS

NODE_PATH="$(npm root -g)" node /tmp/check_pw.js
ls -lh /tmp/pw-verify.png
'

echo "=== 4. Cleanup ==="
cleanup
trap - EXIT
echo "FULL_V020_VERIFY_PASSED"
