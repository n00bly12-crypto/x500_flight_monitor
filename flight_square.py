#!/usr/bin/env python3
"""X500 Square flight | PX4 v1.18.0 · ROS 2 Humble · Gazebo SITL only

Use with a single simulator isolated from real flight controllers.
No arguments or --check: read-only status check
--preview          : Print planned coordinates without ROS
--fly-sitl         : Check readiness, take off, fly one square, and land

Runs without x500_hover.py or a separate flight node.
"""
import argparse
import math
import re
import subprocess
import sys
import time
from pathlib import Path

HEIGHT = 2.0      # Climb relative to takeoff (m)
SIDE = 2.0        # Side length (m)
LEG_TIME = 5.0    # Setpoint travel time per side (s), excluding settling time
PERIOD = 0.05
HOLD, OFFBOARD, LAND = 4, 14, 18
DISARMED, ARMED = 1, 2
COMMANDER = Path.home() / "PX4-Autopilot/build/px4_sitl_default/bin/px4-commander"
CONTROL = "/fmu/in/offboard_control_mode"
TARGET = "/fmu/in/trajectory_setpoint"
CLOCK = time.monotonic


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def route(origin):
    """PX4 NED coordinates. North is +x, east is +y, and up is -z."""
    x, y, z = origin
    return [(x + i*SIDE, y + j*SIDE, z - HEIGHT)
            for i, j in [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]]


def interpolate(a, b, elapsed):
    # Cubic interpolation brings the commanded speed to zero at each corner.
    u = max(0.0, min(elapsed / LEG_TIME, 1.0))
    fraction = u*u*(3.0 - 2.0*u)
    return tuple(x + fraction*(y-x) for x, y in zip(a, b))


def settled(p, goal):
    return (math.hypot(p.x-goal[0], p.y-goal[1]) <= 0.18
            and abs(p.z-goal[2]) <= 0.15
            and math.hypot(p.vx, p.vy) <= 0.15 and abs(p.vz) <= 0.10)


def simulator():
    require(COMMANDER.is_file(), f"Local PX4 SITL executable missing at {COMMANDER}.")
    result = subprocess.run(["gz", "model", "--list"], capture_output=True,
                            text=True, timeout=8, check=True)
    models = re.findall(r"\bx500(?:_\w+)?\b", result.stdout)
    require(models == ["x500_0"], f"Expected one x500_0 in Gazebo. Found {models}.")


def commander(*args):
    # Send mode, arming, and landing requests only to local SITL. Use standard arming checks.
    subprocess.run([str(COMMANDER), *args], check=True, timeout=3)


class SquareFlight:
    def __init__(self, ros, node, msg, qos):
        self.ros, self.node, self.msg = ros, node, msg
        self.values, self.seen = {}, {}
        self.inputs = {
            "status": ("vehicle_status_v4", msg.VehicleStatus, 2.5),
            "ground": ("vehicle_land_detected", msg.VehicleLandDetected, 3.0),
            "pos": ("vehicle_local_position_v1", msg.VehicleLocalPosition, 1.0),
        }
        for key, (name, kind, _) in self.inputs.items():
            node.create_subscription(kind, "/fmu/out/"+name,
                                     lambda value, k=key: self.receive(k, value), qos)

    def receive(self, key, value):
        self.values[key] = value
        self.seen[key] = CLOCK()

    def spin(self, seconds=PERIOD):
        end = CLOCK() + seconds
        while (left := end - CLOCK()) > 0:
            self.ros.spin_once(self.node, timeout_sec=min(left, 0.02))

    def read(self, key):
        name, _, max_age = self.inputs[key]
        require(CLOCK()-self.seen.get(key, -math.inf) < max_age,
                f"{name} is stale. Check that Gazebo is playing and the DDS Agent is connected.")
        return self.values[key]

    def state(self):
        s = self.read("status")
        require((s.system_id, s.component_id) == (1, 1), "Expected PX4 system/component ID 1/1.")
        require(not s.failsafe, "PX4 is in failsafe.")
        require(not getattr(s, "gcs_connection_lost", False), "QGroundControl connection lost.")
        return s

    def position(self):
        p = self.read("pos")
        require(p.xy_valid and p.z_valid and p.v_xy_valid and p.v_z_valid and
                all(map(math.isfinite, (p.x, p.y, p.z, p.vx, p.vy, p.vz))),
                "The position or velocity estimate is invalid.")
        return p

    def ground_state(self):
        s = self.state()
        require(s.arming_state == DISARMED and self.read("ground").landed,
                "The vehicle must be landed and disarmed.")
        return s

    def check_graph(self, own=0):
        for topic, _, _ in self.inputs.values():
            count = self.node.count_publishers("/fmu/out/"+topic)
            require(count == 1, f"Publisher count on {topic} is {count}. Use a single SITL instance.")
        for topic in (CONTROL, TARGET):
            require(self.node.count_publishers(topic) == own and
                    self.node.count_subscribers(topic) == 1,
                    f"Unexpected connection count on {topic}. Check for duplicate control nodes and verify DDS.")

    def prepare(self, fly):
        print("Gazebo x500_0 found | Waiting for ROS 2 and PX4")
        deadline = CLOCK()+12
        while True:
            self.spin(0.4)
            missing = [name for name, _, _ in self.inputs.values()
                       if not self.node.count_publishers("/fmu/out/"+name)]
            if not missing and len(self.seen) == 3 and all(
                    self.node.count_subscribers(t) for t in (CONTROL, TARGET)):
                break
            if CLOCK() >= deadline:
                raise RuntimeError(f"ROS 2 connection timed out. Missing publishers {missing}; received {list(self.seen)}.")
        self.spin(0.6)
        self.check_graph()
        s = self.ground_state()
        self.position()
        print(f"Ground check | nav_state={s.nav_state} preflight={s.pre_flight_checks_pass}")
        # Restore Hold on the ground if a previous flight left Offboard or Land selected.
        if fly and s.nav_state in (OFFBOARD, LAND):
            print("Requesting Hold to clear the previous flight mode.")
            commander("mode", "auto:loiter")
            self.spin(0.5)
        if not fly and s.nav_state != HOLD:
            raise RuntimeError(f"Current mode {s.nav_state}. Select Hold in QGroundControl and rerun preflight.")
        deadline = CLOCK()+8
        while True:
            s = self.ground_state()
            if s.nav_state == HOLD and s.pre_flight_checks_pass:
                break
            if CLOCK() > deadline:
                require(s.nav_state == HOLD,
                        f"Current mode {s.nav_state}. Select Hold in QGroundControl. "
                        "Preflight check mode is read-only.")
                raise RuntimeError("preflight=False. Check the readiness warning in QGroundControl.")
            self.spin(0.1)
        self.check_graph()
        p = self.position()
        self.origin = (p.x, p.y, p.z)
        self.resets = (p.xy_reset_counter, p.z_reset_counter)
        print("Ground check passed | Hold, disarmed, preflight=True")

    def pulse(self, goal=None):
        s, p = self.state(), self.position()
        require(self.resets == (p.xy_reset_counter, p.z_reset_counter), "The position estimate origin changed.")
        x, y, z = self.origin
        require(-0.8 < p.x-x < SIDE+0.8 and -0.8 < p.y-y < SIDE+0.8
                and -0.5 < z-p.z < HEIGHT+0.8, "The vehicle left the planned flight bounds.")
        stamp = self.node.get_clock().now().nanoseconds // 1000
        self.beat.publish(self.msg.OffboardControlMode(timestamp=stamp, position=True))
        if goal is not None:
            require(s.nav_state == OFFBOARD, "PX4 left Offboard mode")
            sp = self.msg.TrajectorySetpoint()
            sp.timestamp = stamp
            sp.position = list(goal)
            sp.velocity = sp.acceleration = sp.jerk = [math.nan]*3
            sp.yaw = sp.yawspeed = math.nan
            self.target.publish(sp)
        self.spin()

    def enter_offboard(self):
        self.check_graph()
        self.beat = self.node.create_publisher(self.msg.OffboardControlMode, CONTROL, 10)
        self.target = self.node.create_publisher(self.msg.TrajectorySetpoint, TARGET, 10)
        for _ in range(44):
            self.pulse()
        self.check_graph(1)
        s = self.ground_state()
        require(s.nav_state == HOLD and s.pre_flight_checks_pass, "Confirm preflight in Hold")
        commander("mode", "offboard")
        deadline = CLOCK()+4
        while self.ground_state().nav_state != OFFBOARD:
            require(CLOCK() < deadline, "PX4 did not accept Offboard mode.")
            self.pulse()
        # Hold the ground position before arming. Send the climb setpoint after arming is confirmed.
        for _ in range(12):
            self.pulse(self.origin)
        self.check_graph(1)
        s = self.ground_state()
        require(s.nav_state == OFFBOARD and s.pre_flight_checks_pass, "Pre-arming checks failed")

    def follow(self):
        points = route(self.origin)
        airborne = False
        for i, end in enumerate(points):
            label = ("Takeoff", "North", "East", "South", "West · return to start")[i]
            print(f"[{i+1}/5] {label} | NED target {tuple(round(v,2) for v in end)}")
            start = self.position().timestamp
            stable = None
            deadline = CLOCK() + (45 if i == 0 else 30)
            last_stamp = start
            while True:
                require(CLOCK() < deadline, f"Timed out reaching {label}")
                s, p, land = self.state(), self.position(), self.read("ground")
                require(s.arming_state == ARMED, "Vehicle disarmed in flight")
                require(p.timestamp >= last_stamp, "Simulation time reset")
                if p.timestamp-last_stamp > 300000:
                    stable = None
                last_stamp = p.timestamp
                airborne |= not land.landed
                require(not (airborne and land.landed), "Ground contact during the flight path")
                dt = (p.timestamp-start)*1e-6
                goal = interpolate(points[i-1], end, dt) if i else end
                self.pulse(goal)
                if airborne and (not i or dt >= LEG_TIME) and settled(p, end):
                    if stable is None:
                        stable = p.timestamp
                    if p.timestamp-stable >= (5000000 if i in (0, 4) else 1000000):
                        print(label, "position and speed criteria met")
                        break
                else:
                    stable = None

    def finish(self, attempted):
        if attempted:
            print("SITL landing requested")
            commander("land")
            deadline = CLOCK()+35
            while True:
                self.spin(0.1)
                if (self.read("status").arming_state == DISARMED and self.read("ground").landed):
                    print("Landed and disarmed")
                    break
                require(CLOCK() < deadline, "Landing confirmation timed out. Check the PX4 console.")
        s = self.ground_state()
        if s.nav_state in (OFFBOARD, LAND):
            commander("mode", "auto:loiter")
            self.spin(1)
            require(self.ground_state().nav_state == HOLD, "Could not confirm Hold after landing")

    def fly(self):
        attempted = False
        try:
            self.enter_offboard()
            attempted = True
            commander("arm")
            until = CLOCK()+3
            while self.state().arming_state != ARMED:
                require(CLOCK() < until, "Arming confirmation timed out")
                self.pulse(self.origin)
            self.follow()
        finally:
            self.finish(attempted)
        print("Square flight complete")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--check", action="store_true", help="Read-only preflight check (default)")
    opts.add_argument("--preview", action="store_true", help="Preview the route")
    opts.add_argument("--fly-sitl", action="store_true", help="Run on one Gazebo X500")
    args = parser.parse_args()
    if args.preview:
        for i, (x,y,z) in enumerate(route((0., 0., 0.))):
            print(f"Waypoint {i} · North {x:.1f} m, east {y:.1f} m, altitude {-z:.1f} m")
        return
    simulator()
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.signals import SignalHandlerOptions
    from px4_msgs import msg
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("x500_square_sitl")
    try:
        mission = SquareFlight(rclpy, node, msg, qos_profile_sensor_data)
        mission.prepare(args.fly_sitl)
        if args.fly_sitl:
            mission.fly()
        else:
            print("CHECK OK - no flight commands sent")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ImportError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("Flight script stopped |", exc or "Canceled by the user", file=sys.stderr)
        sys.exit(1)
