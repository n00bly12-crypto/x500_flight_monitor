#!/usr/bin/env bash
# Keep this parent alive so stop_x500_live can identify only our process tree.
set -eo pipefail
export X500_SIM_OWNER="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export GZ_PARTITION="x500_live_$(id -u)"
case "$1" in
    qgc) "$HOME/QGroundControl-x86_64.AppImage" ;;
    *) echo "Unknown X500 component" >&2; exit 2 ;;
esac
exit 0
