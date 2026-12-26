#!/usr/bin/env bash
set -euo pipefail

RUN_DIR="/tmp/m3pod-run"
mkdir -p "${RUN_DIR}"

DISPLAY_NUM="${DISPLAY:-:99}"
RES="${M3POD_DISPLAY_RES:-1600x900x24}"
VNC_PORT="${M3POD_VNC_PORT:-5900}"
NOVNC_PORT="${M3POD_NOVNC_PORT:-6080}"

is_running() {
    local pidfile="$1"
    [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null
}

if ! is_running "${RUN_DIR}/xvfb.pid"; then
    Xvfb "${DISPLAY_NUM}" -screen 0 "${RES}" -nolisten tcp >"${RUN_DIR}/xvfb.log" 2>&1 &
    echo $! > "${RUN_DIR}/xvfb.pid"
    sleep 0.5
fi

if ! is_running "${RUN_DIR}/openbox.pid"; then
    DISPLAY="${DISPLAY_NUM}" openbox >"${RUN_DIR}/openbox.log" 2>&1 &
    echo $! > "${RUN_DIR}/openbox.pid"
    sleep 0.3
fi

if ! is_running "${RUN_DIR}/x11vnc.pid"; then
    VNC_AUTH_ARGS=(-nopw)
    if [ -n "${M3POD_VNC_PASSWORD:-}" ]; then
        x11vnc -storepasswd "${M3POD_VNC_PASSWORD}" "${RUN_DIR}/vnc.pass" >/dev/null 2>&1
        chmod 600 "${RUN_DIR}/vnc.pass"
        VNC_AUTH_ARGS=(-rfbauth "${RUN_DIR}/vnc.pass")
    fi
    x11vnc \
        -display "${DISPLAY_NUM}" \
        -forever \
        -shared \
        -localhost \
        -rfbport "${VNC_PORT}" \
        "${VNC_AUTH_ARGS[@]}" \
        >"${RUN_DIR}/x11vnc.log" 2>&1 &
    echo $! > "${RUN_DIR}/x11vnc.pid"
    sleep 0.3
fi

if ! is_running "${RUN_DIR}/websockify.pid"; then
    websockify --web /usr/share/novnc "${NOVNC_PORT}" "127.0.0.1:${VNC_PORT}" \
        >"${RUN_DIR}/websockify.log" 2>&1 &
    echo $! > "${RUN_DIR}/websockify.pid"
fi

echo "m3pod display started on DISPLAY=${DISPLAY_NUM} (${RES}), noVNC port=${NOVNC_PORT}"
