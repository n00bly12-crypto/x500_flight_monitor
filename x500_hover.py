#!/usr/bin/env python3
"""PX4 v1.18 / Gazebo X500 / ROS 2 Humble. For a single SITL instance.

The default run and --check are read-only. Each flight computes a new
setpoint from the current position. Use only with a simulator isolated from real flight controllers.
"""
import argparse
import math
from pathlib import Path
import subprocess
import sys
import time

HEIGHT = 2.0
HOVER_S = 5.0
BIN = Path.home() / "PX4-Autopilot/build/px4_sitl_default/bin"
COMMANDER = BIN / "px4-commander"
HOLD, OFFBOARD = 4, 14
DISARMED, ARMED = 1, 2
INPUTS = ("offboard_control_mode", "trajectory_setpoint")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def check_simulator():
    require(COMMANDER.is_file(), f"Check the SITL executable at {COMMANDER}.")
    models = subprocess.check_output(
        ["gz", "model", "--list"], text=True, timeout=10,
        stderr=subprocess.DEVNULL)
    require("x500_0" in models.split(), "Could not find x500_0 in Gazebo.")
    print("Gazebo model = x500_0")


def target_from(p):
    # In NED, z decreases as the aircraft climbs. Use the position from this run.
    require(p.xy_valid and p.z_valid, "The position estimate is invalid.")
    require(all(math.isfinite(v) for v in (p.x, p.y, p.z)), "The position contains a nonfinite coordinate.")
    return [float(p.x), float(p.y), float(p.z - HEIGHT)]


class X500:
    def __init__(self, node, qos, msg):
        self.node, self.msg = node, msg
        self.data, self.seen = {}, {}
        self.topics = {
            "status": ("/fmu/out/vehicle_status_v4", msg.VehicleStatus),
            "land": ("/fmu/out/vehicle_land_detected", msg.VehicleLandDetected),
            "pos": ("/fmu/out/vehicle_local_position_v1", msg.VehicleLocalPosition),
        }
        for key, (topic, kind) in self.topics.items():
            node.create_subscription(kind, topic, self.callback(key), qos)

    def callback(self, key):
        def receive(value):
            self.data[key] = value
            self.seen[key] = time.monotonic()
        return receive

    def spin(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=max(0, min(0.02, end - time.monotonic())))

    def read(self, allow_failsafe=False):
        now = time.monotonic()
        for key, limit in (("status", 2.5), ("land", 3.0), ("pos", 1.0)):
            require(key in self.seen and now - self.seen[key] < limit,
                    f"No recent data on {self.topics[key][0]}.")
        s, p = self.data["status"], self.data["pos"]
        require((s.system_id, s.component_id) == (1, 1), "Expected PX4 system/component ID 1/1.")
        require(allow_failsafe or not s.failsafe, "PX4 is in failsafe.")
        return s, self.data["land"].landed, p

    def check(self):
        self.spin(3.0)
        for topic, _ in self.topics.values():
            require(self.node.count_publishers(topic) == 1, f"Expected one publisher on {topic}.")
        for name in INPUTS:
            topic = "/fmu/in/" + name
            require(self.node.count_publishers(topic) == 0, f"A control node is already publishing on {topic}.")
            require(self.node.count_subscribers(topic) == 1, f"Expected one subscriber on {topic}.")
        s, landed, p = self.read()
        print(f"ID = 1/1  nav_state = {s.nav_state}  arming_state = {s.arming_state}")
        print(f"landed = {landed}  failsafe = {s.failsafe}  preflight = {s.pre_flight_checks_pass}")
        require(s.arming_state == DISARMED and landed, "The vehicle must be landed and disarmed.")
        require(s.nav_state == HOLD, "Switch to Hold before running the preflight check.")
        require(s.pre_flight_checks_pass, "PX4 preflight failed. Check QGroundControl.")
        self.goal = target_from(p)
        self.resets = (p.xy_reset_counter, p.z_reset_counter)
        print(f"Start NED (m)  = [{p.x:.3f}, {p.y:.3f}, {p.z:.3f}]")
        print(f"Target NED (m) = [{p.x:.3f}, {p.y:.3f}, {self.goal[2]:.3f}]")
        print(f"Rise = {HEIGHT:.2f} m  |  yaw = unspecified")

    def pulse(self, position=False):
        s, _, p = self.read()
        require(p.xy_valid and p.z_valid, "Position estimation stopped")
        require(self.resets == (p.xy_reset_counter, p.z_reset_counter), "Position reference changed")
        stamp = self.node.get_clock().now().nanoseconds // 1000
        self.control.publish(self.msg.OffboardControlMode(timestamp=stamp, position=True))
        if position:
            require(s.nav_state == OFFBOARD, "PX4 left Offboard mode")
            sp = self.msg.TrajectorySetpoint()
            sp.timestamp = stamp
            sp.position = self.goal
            sp.velocity = sp.acceleration = sp.jerk = [math.nan] * 3
            sp.yaw = sp.yawspeed = math.nan
            self.setpoints.publish(sp)
        self.spin(0.05)

    def mode(self, main, sub=0):
        m = self.msg.VehicleCommand()
        m.timestamp = self.node.get_clock().now().nanoseconds // 1000
        m.command = self.msg.VehicleCommand.VEHICLE_CMD_DO_SET_MODE
        m.param1, m.param2, m.param3 = 1.0, float(main), float(sub)
        m.target_system, m.target_component = 1, 1
        m.source_system, m.source_component = 1, 191
        m.from_external = True
        self.commands.publish(m)

    def track(self):
        start = report = time.monotonic()
        stable = None
        while time.monotonic() - start < 30.0:
            self.pulse(position=True)
            s, landed, p = self.read()
            now = time.monotonic()
            height = self.goal[2] + HEIGHT - p.z
            offset = math.hypot(p.x - self.goal[0], p.y - self.goal[1])
            require(offset < 1.0 and -0.5 < height < HEIGHT + 1.0, "The vehicle left the flight bounds.")
            if now >= report:
                print(f"Rise = {height:.2f} m  XY offset = {offset:.2f} m", flush=True)
                report = now + 0.5
            if s.arming_state != ARMED:
                require(now - start < 3.0, "Could not confirm arming.")
                continue
            if not landed and abs(height - HEIGHT) <= 0.20 and offset <= 0.35:
                stable = stable or now
                if now - stable >= HOVER_S:
                    print("Hover confirmed")
                    return
            else:
                stable = None
        raise RuntimeError("Could not confirm a hover within the time limit.")

    def restore_hold(self):
        status, landed, _ = self.read(allow_failsafe=True)
        require(landed and status.arming_state == DISARMED, "Hold can be restored after landing and disarming.")
        if status.nav_state != HOLD:
            subprocess.run([str(COMMANDER), "mode", "auto:loiter"], timeout=3, check=True)
            until = time.monotonic() + 4.0
            while time.monotonic() < until:
                self.spin(0.2)
                status, landed, _ = self.read(allow_failsafe=True)
                if landed and status.arming_state == DISARMED and status.nav_state == HOLD:
                    break
            else:
                raise RuntimeError("Could not confirm Hold after landing.")
        print("Hold restored", flush=True)

    def recover(self, arm_requested):
        # Local SITL commands keep the landing and Hold requests on the simulator.
        if not arm_requested:
            self.restore_hold()
            return
        print("SITL landing requested", flush=True)
        subprocess.run([str(COMMANDER), "land"], timeout=3, check=False)
        self.spin(1.5)
        until = time.monotonic() + 25
        while time.monotonic() < until:
            s, landed, _ = self.read(allow_failsafe=True)
            if landed and s.arming_state == DISARMED:
                print("Landed and disarmed", flush=True)
                self.restore_hold()
                return
            self.spin(0.2)
        raise RuntimeError("Could not confirm landing and disarming. Check the PX4 console.")

    def fly_sitl(self):
        create = self.node.create_publisher
        self.control = create(self.msg.OffboardControlMode, "/fmu/in/" + INPUTS[0], 10)
        self.setpoints = create(self.msg.TrajectorySetpoint, "/fmu/in/" + INPUTS[1], 10)
        self.commands = create(self.msg.VehicleCommand, "/fmu/in/vehicle_command", 10)
        for _ in range(45):
            self.pulse()
        require(all(pub.get_subscription_count() == 1 for pub in
                    (self.control, self.setpoints, self.commands)), "Check the PX4 connection counts.")
        arm_requested = False
        try:
            self.mode(6)
            for _ in range(60):
                self.pulse()
                if self.read()[0].nav_state == OFFBOARD:
                    break
            for _ in range(12):
                self.pulse(position=True)
            s, landed, _ = self.read()
            require(s.nav_state == OFFBOARD and landed and s.arming_state == DISARMED
                    and s.pre_flight_checks_pass, "Arming conditions were not met")
            arm_requested = True
            subprocess.run([str(COMMANDER), "arm"], check=True, timeout=2)
            self.track()
        finally:
            self.recover(arm_requested)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check status and the relative setpoint (default)")
    mode.add_argument("--fly-sitl", action="store_true", help="Run the 2 m hover exercise on one Gazebo X500")
    args = parser.parse_args()
    check_simulator()
    global rclpy
    import rclpy
    from rclpy.signals import SignalHandlerOptions
    from rclpy.qos import qos_profile_sensor_data
    from px4_msgs import msg
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("x500_hover_lab")
    try:
        sim = X500(node, qos_profile_sensor_data, msg)
        sim.check()
        if args.fly_sitl:
            sim.fly_sitl()
        else:
            print("CHECK OK - no flight commands sent")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ImportError, subprocess.SubprocessError) as error:
        print("CHECK/TEST STOPPED -", error, file=sys.stderr)
        sys.exit(1)
