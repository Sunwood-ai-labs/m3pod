#!/usr/bin/env bash
set -euo pipefail

mkdir -p /tmp/m3pod-run

cleanup() {
    if [ -x /opt/m3pod/display-stop.sh ]; then
        /opt/m3pod/display-stop.sh >/dev/null 2>&1 || true
    fi
    exit 0
}

trap cleanup SIGTERM SIGINT

if [ "${M3POD_AUTO_DISPLAY:-0}" = "1" ]; then
    /opt/m3pod/display-start.sh
fi

sleep infinity &
wait $!
