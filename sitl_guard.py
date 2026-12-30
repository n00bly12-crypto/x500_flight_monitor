"""Launch coordination for both local X500 SITL dashboards, Linux/WSL only."""
from pathlib import Path
import os
import socket
import subprocess
import threading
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


_scene_lock = threading.Lock()
_scene_node = None


def check_x500():
    """Ask the launching monitor for a new check, or query directly when standalone."""
    fd = os.environ.pop("X500_SCENE_FD", None)
    if fd is None:
        return query_scene()
    with socket.socket(fileno=int(fd)) as channel:
        channel.settimeout(6)
        channel.sendall(b"?")
        if channel.recv(1) != b"Y":
            raise RuntimeError("Gazebo did not confirm one x500_0 in the default world.")


def serve_check(channel):
    # A private, one-shot socket inherited only by the launched script.
    with channel:
        channel.settimeout(10)
        try:
            if channel.recv(1) == b"?":
                query_scene()
                channel.sendall(b"Y")
        except (OSError, RuntimeError):
            return  # EOF fails the check in the child.


def warm_scene():
    # Complete initial transport discovery early. Never cache model results.
    for _ in range(5):
        try:
            query_scene()
            return
        except RuntimeError:
            time.sleep(1)


def query_scene():
    """Reuse the transport connection, reading the current scene every time."""
    global _scene_node
    try:
        from gz.transport13 import Node
        from gz.msgs10.empty_pb2 import Empty
        from gz.msgs10.scene_pb2 import Scene
        from gz.msgs10.stringmsg_v_pb2 import StringMsg_V
        with _scene_lock:
            if _scene_node is None:
                _scene_node = Node()
            ok, worlds = _scene_node.request("/gazebo/worlds", Empty(), Empty, StringMsg_V, 2000)
            if not ok or list(worlds.data) != ["default"]:
                raise RuntimeError("Expected one Gazebo world named default.")
            ok, scene = _scene_node.request("/world/default/scene/info", Empty(), Empty, Scene, 2500)
    except (ImportError, OSError, ValueError) as exc:
        raise RuntimeError("Cannot query Gazebo. Check the Harmonic Python bindings.") from exc
    if not ok or [m.name for m in scene.model if m.name.startswith("x500")] != ["x500_0"]:
        raise RuntimeError("Expected one Gazebo X500 named x500_0.")


def prepare(m, argv):
    ground(m)
    query_scene()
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
