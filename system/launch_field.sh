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
python3 -B "$here/pov_world.py" "$field"
export GZ_SIM_RESOURCE_PATH="$field:$GZ_SIM_RESOURCE_PATH"
# WSLg can unload D3D12 before OGRE's thread-local destructors run.
# Keep the system library resident only in Gazebo, including the optional GUI.
gz_command=(gz sim)
core=/usr/lib/wsl/lib/libd3d12core.so
if [[ -r "$core" ]]; then
    gz_command=(env "LD_PRELOAD=$core${LD_PRELOAD:+:$LD_PRELOAD}" gz sim)
fi
"${gz_command[@]}" -r -s --render-engine-server ogre "$field/field.sdf" &
gz_pid=$!
cleanup_gazebo() {
    if [[ -n "${gui_pid:-}" ]]; then
        kill "$gui_pid" 2>/dev/null || true
    fi
    kill -TERM "$gz_pid" 2>/dev/null || true
    local status=0
    wait "$gz_pid" || status=$?
    echo "[Gazebo] Server exit status: $status"
}
trap cleanup_gazebo EXIT
for i in {1..60}; do
    kill -0 "$gz_pid" || exit 1
    if gz topic -l | grep -q '^/world/default/clock$'; then
        if [[ "${X500_GZ_GUI:-0}" == 1 ]]; then
            "${gz_command[@]}" -g &
            gui_pid=$!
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
