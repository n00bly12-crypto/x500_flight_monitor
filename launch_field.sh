#!/usr/bin/env bash
set -eo pipefail
export X500_SIM_OWNER="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export GZ_PARTITION="x500_live_$(id -u)"
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$HOME/PX4-Autopilot"
if [[ ! -f build/px4_sitl_default/rootfs/gz_env.sh || ! -x build/px4_sitl_default/bin/px4 ]]; then
    make px4_sitl
fi
source build/px4_sitl_default/rootfs/gz_env.sh
field=$(mktemp -d)
python3 "$here/pov_world.py" "$field"
export GZ_SIM_RESOURCE_PATH="$field:$GZ_SIM_RESOURCE_PATH"
# Allow WSLg to use the host GPU. The physics server renders only sensor views.
gz sim -r -s --render-engine-server ogre "$field/field.sdf" &
gz_pid=$!
trap 'kill "$gz_pid" 2>/dev/null || true' EXIT
for i in {1..60}; do
    kill -0 "$gz_pid" || exit 1
    if gz topic -l | grep -q '^/world/default/clock$'; then
        if [[ "${X500_GZ_GUI:-0}" == 1 ]]; then
            gz sim -g &
            gui_pid=$!
            trap 'kill "$gz_pid" "$gui_pid" 2>/dev/null || true' EXIT
        fi
        # Match the gz_x500 target, with pxh disabled. Hidden WSL has no
        # interactive stdin and the PX4 shell can spin on EOF.
        PX4_SIM_MODEL=gz_x500 GZ_IP=127.0.0.1 build/px4_sitl_default/bin/px4 -d
        exit
    fi
    sleep 1
done
echo "X500 Live: Gazebo world did not start." >&2
exit 1
