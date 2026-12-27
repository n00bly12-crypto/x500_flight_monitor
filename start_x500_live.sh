#!/usr/bin/env bash
set -eo pipefail

cd -- "$(dirname -- "$0")"
source /opt/ros/humble/setup.bash
source "$HOME/px4_ros2_ws/install/setup.bash"
command -v MicroXRCEAgent >/dev/null || {
    echo "MicroXRCEAgent was not found in the Ubuntu PATH." >&2
    exit 1
}
test -f x500_display.py && test -f X500_Monitor.html || {
    echo "Keep x500_display.py and X500_Monitor.html beside this launcher." >&2
    exit 1
}

runtime_dir="${XDG_RUNTIME_DIR:-/tmp}"
exec 9>"$runtime_dir/x500-live-$(id -u).lock"
if ! flock -n 9; then
    echo "X500 Live is already supervised in this Ubuntu session."
    exit 0
fi

agent_pid=
monitor_pid=
cleanup() {
    for pid in "$monitor_pid" "$agent_pid"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT
trap 'exit 0' INT TERM

while true; do
    if [[ -z "$agent_pid" ]] || ! kill -0 "$agent_pid" 2>/dev/null; then
        if [[ -n "$agent_pid" ]]; then
            wait "$agent_pid" || true
            echo "DDS Agent stopped. Checking UDP 8888 before restarting it."
            agent_pid=
        fi
        if [[ -z "$(ss -H -lun 'sport = :8888')" ]]; then
            echo "Starting PX4 DDS Agent on UDP 8888."
            MicroXRCEAgent udp4 -p 8888 9>&- &
            agent_pid=$!
        fi
    fi
    if [[ -z "$monitor_pid" ]] || ! kill -0 "$monitor_pid" 2>/dev/null; then
        if [[ -n "$monitor_pid" ]]; then
            wait "$monitor_pid" || true
            echo "X500 monitor stopped. Checking TCP 8765 before restarting it."
            monitor_pid=
        fi
        if [[ -z "$(ss -H -ltn 'sport = :8765')" ]]; then
            echo "Starting X500 monitor on http://127.0.0.1:8765/#live."
            python3 -u x500_display.py 9>&- &
            monitor_pid=$!
        fi
    fi
    sleep 2
done
