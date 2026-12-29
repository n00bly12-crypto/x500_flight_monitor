"""Launch coordination for both local X500 SITL dashboards, Linux/WSL only."""
from pathlib import Path
import os
import re
import socket
import subprocess
import time

HOLD, OFFBOARD, LAND = 4, 14, 18
BUILD = Path.home() / "PX4-Autopilot/build/px4_sitl_default"


def reserve():
    # The child inherits this descriptor, so a server restart cannot free a busy slot.
    slot = socket.socket(socket.AF_UNIX)
    try:
        slot.bind("\0x500-live-flight-" + str(os.getuid()))
    except OSError as exc:
        slot.close()
        raise RuntimeError("Another X500 script or preflight check is already running.") from exc
    return slot


def ground(m):
    state = m.snapshot(-1, 0, limit=0)
    if state["stale"]:
        raise RuntimeError("Waiting for fresh PX4 data: " + ", ".join(state["stale"]) +
                           ". Check Gazebo clock and DDS. No mode change or launch.")
    if (state["armed"] is not False or state["landed"] is not True
            or not m.ready_to_launch() or state["failsafe"] is not False):
        raise RuntimeError("Waiting for a landed, disarmed X500 with valid position and no failsafe.")
    return state


def local_status():
    # Use only the local PX4 SITL instance, never a ROS/MAVLink mode command.
    try:
        pids = subprocess.check_output(["pgrep", "-x", "px4"], text=True, timeout=1).split()
        if len(pids) != 1 or (Path("/proc") / pids[0] / "exe").resolve() != BUILD / "bin/px4":
            raise RuntimeError("Hold recovery requires a single local PX4 SITL process.")
        status = subprocess.check_output([str(BUILD / "bin/px4-commander"), "status"],
                                         cwd=BUILD / "rootfs", text=True, timeout=2,
                                         stderr=subprocess.STDOUT)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Could not verify local PX4 SITL status.") from exc
    if "Disarmed" not in status or "in failsafe: no" not in status:
        raise RuntimeError("Local SITL is not confirmed disarmed and free of failsafe.")
    return status


def request_hold():
    try:
        subprocess.run([str(BUILD / "bin/px4-commander"), "mode", "auto:loiter"],
                       cwd=BUILD / "rootfs", timeout=2, check=True, capture_output=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Local SITL did not accept Hold. No script started.") from exc


def prepare(m, argv):
    ground(m)
    try:
        models = subprocess.check_output(["gz", "model", "--list"], timeout=5, text=True,
                                         stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Gazebo did not answer. Check the simulator clock.") from exc
    if re.findall(r"(?m)^\s*-\s+(x500\S*)", models) != ["x500_0"]:
        raise RuntimeError("Expected one Gazebo X500 named x500_0.")
    state = ground(m)
    if "--check" not in argv and "--fly-sitl" not in argv:
        return ""
    mode = state["navState"]
    if mode == HOLD:
        return ""
    if mode not in (OFFBOARD, LAND):
        raise RuntimeError("Automatic Hold is only available from Offboard or Land on the ground.")
    status = local_status()
    expected = "Offboard" if mode == OFFBOARD else "Land"
    if "navigation mode: " + expected not in status:
        raise RuntimeError("PX4 and dashboard modes disagree. No script started.")
    for topic in ("vehicle_status_v4", "vehicle_land_detected", "vehicle_local_position_v1"):
        if m.node.count_publishers("/fmu/out/" + topic) != 1:
            raise RuntimeError("Expected exactly one PX4 source. Check DDS before retrying.")
    for topic in ("offboard_control_mode", "trajectory_setpoint"):
        if m.node.count_publishers("/fmu/in/" + topic):
            raise RuntimeError("An Offboard controller is active. Automatic Hold blocked.")
    if ground(m)["navState"] != mode:
        raise RuntimeError("Mode changed during preparation. Retry when stable.")
    sent = time.monotonic()
    request_hold()
    while time.monotonic() - sent < 5:
        state = ground(m)
        if state["navState"] not in (mode, HOLD):
            raise RuntimeError("Unexpected mode change. No script started.")
        if (state["navState"] == HOLD and state["preflight"] is True
                and all(m.last[k] > sent for k in ("position", "status", "land"))):
            return f"X500 Live: {expected} -> Hold confirmed on the ground.\n"
        time.sleep(.08)
    raise RuntimeError("Hold or PX4 preflight not confirmed. Check QGroundControl. No script started.")
