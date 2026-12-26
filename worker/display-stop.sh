#!/usr/bin/env bash
set -euo pipefail

RUN_DIR="/tmp/m3pod-run"
VIEWER_ONLY="${1:-}"

stop_pid() {
    local name="$1"
    local pidfile="${RUN_DIR}/${name}.pid"
    if [ -f "${pidfile}" ]; then
        local pid
        pid="$(cat "${pidfile}")"
        if kill -0 "${pid}" 2>/dev/null; then
            kill "${pid}" 2>/dev/null || true
        fi
        rm -f "${pidfile}"
    fi
}

stop_pid websockify
stop_pid x11vnc

if [ "${VIEWER_ONLY}" != "--viewer-only" ]; then
    stop_pid openbox
    stop_pid xvfb
    echo "m3pod display stopped (all display processes)"
else
    echo "m3pod viewer stopped (Xvfb/Openbox kept running)"
fi
