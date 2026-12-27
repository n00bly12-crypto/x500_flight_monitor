#!/usr/bin/env python3
"""PX4 v1.18 / Gazebo X500 / ROS 2 Humble. 단일 SITL 실습 전용.

기본 실행과 --check는 읽기 전용이다. 매번 현재 위치에서 목표점을 새로
계산한다. 실제 비행제어기가 연결된 환경에서는 사용하지 않는다.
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
    require(COMMANDER.is_file(), f"SITL 실행 파일을 확인해 줘. {COMMANDER}")
    models = subprocess.check_output(
        ["gz", "model", "--list"], text=True, timeout=10,
        stderr=subprocess.DEVNULL)
    require("x500_0" in models.split(), "Gazebo에서 x500_0을 찾지 못했어.")
    print("Gazebo model = x500_0")


def target_from(p):
    # NED 좌표계에서 상승하면 z가 감소한다. 이전 실행의 좌표는 재사용하지 않는다.
    require(p.xy_valid and p.z_valid, "위치 추정값이 유효하지 않아.")
    require(all(math.isfinite(v) for v in (p.x, p.y, p.z)), "좌표에 유한하지 않은 값이 있어.")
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
                    f"최신 데이터가 없어. {self.topics[key][0]}")
        s, p = self.data["status"], self.data["pos"]
        require((s.system_id, s.component_id) == (1, 1), "예상한 PX4 ID 1/1과 달라.")
        require(allow_failsafe or not s.failsafe, "PX4가 failsafe 상태야.")
        return s, self.data["land"].landed, p

    def check(self):
        self.spin(3.0)
        for topic, _ in self.topics.values():
            require(self.node.count_publishers(topic) == 1, f"송신기 수가 1이 아니야. {topic}")
        for name in INPUTS:
            topic = "/fmu/in/" + name
            require(self.node.count_publishers(topic) == 0, f"기존 제어 노드가 실행 중이야. {topic}")
            require(self.node.count_subscribers(topic) == 1, f"구독자 수가 1이 아니야. {topic}")
        s, landed, p = self.read()
        print(f"ID = 1/1  nav_state = {s.nav_state}  arming_state = {s.arming_state}")
        print(f"landed = {landed}  failsafe = {s.failsafe}  preflight = {s.pre_flight_checks_pass}")
        require(s.arming_state == DISARMED and landed, "시동이 꺼진 지상 상태에서만 진행해.")
        require(s.nav_state == HOLD and s.pre_flight_checks_pass, "Hold와 PX4 비행 전 점검을 확인해.")
        self.goal = target_from(p)
        self.resets = (p.xy_reset_counter, p.z_reset_counter)
        print(f"Start NED (m)  = [{p.x:.3f}, {p.y:.3f}, {p.z:.3f}]")
        print(f"Target NED (m) = [{p.x:.3f}, {p.y:.3f}, {self.goal[2]:.3f}]")
        print(f"Rise = {HEIGHT:.2f} m  |  yaw = unspecified")

    def pulse(self, position=False):
        s, _, p = self.read()
        require(p.xy_valid and p.z_valid, "위치 추정 중단")
        require(self.resets == (p.xy_reset_counter, p.z_reset_counter), "위치 기준점 변경")
        stamp = self.node.get_clock().now().nanoseconds // 1000
        self.control.publish(self.msg.OffboardControlMode(timestamp=stamp, position=True))
        if position:
            require(s.nav_state == OFFBOARD, "Offboard 모드 이탈")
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
            require(offset < 1.0 and -0.5 < height < HEIGHT + 1.0, "비행 범위를 벗어났어.")
            if now >= report:
                print(f"Rise = {height:.2f} m  XY offset = {offset:.2f} m", flush=True)
                report = now + 0.5
            if s.arming_state != ARMED:
                require(now - start < 3.0, "시동 상태를 확인하지 못했어.")
                continue
            if not landed and abs(height - HEIGHT) <= 0.20 and offset <= 0.35:
                stable = stable or now
                if now - stable >= HOVER_S:
                    print("Hover confirmed")
                    return
            else:
                stable = None
        raise RuntimeError("제한 시간 내에 호버링을 확인하지 못했어.")

    def recover(self, arm_requested):
        # 실제 기체로 시동/착륙을 전송하지 않도록 로컬 SITL 명령만 사용한다.
        if not arm_requested:
            self.mode(4, 3)
            self.spin(1.5)
            return
        print("SITL landing requested", flush=True)
        subprocess.run([str(COMMANDER), "land"], timeout=3, check=False)
        self.spin(1.5)
        until = time.monotonic() + 25
        while time.monotonic() < until:
            s, landed, _ = self.read(allow_failsafe=True)
            if landed and s.arming_state == DISARMED:
                print("Landed and disarmed")
                return
            self.spin(0.2)
        raise RuntimeError("착륙 및 시동 해제 미확인. PX4 콘솔에서 상태를 확인해.")

    def fly_sitl(self):
        create = self.node.create_publisher
        self.control = create(self.msg.OffboardControlMode, "/fmu/in/" + INPUTS[0], 10)
        self.setpoints = create(self.msg.TrajectorySetpoint, "/fmu/in/" + INPUTS[1], 10)
        self.commands = create(self.msg.VehicleCommand, "/fmu/in/vehicle_command", 10)
        for _ in range(45):
            self.pulse()
        require(all(pub.get_subscription_count() == 1 for pub in
                    (self.control, self.setpoints, self.commands)), "PX4 연결 수를 확인해.")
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
                    and s.pre_flight_checks_pass, "시동 전 조건 미충족")
            arm_requested = True
            subprocess.run([str(COMMANDER), "arm"], check=True, timeout=2)
            self.track()
        finally:
            self.recover(arm_requested)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="상태와 상대 목표점만 확인 (기본)")
    mode.add_argument("--fly-sitl", action="store_true", help="단일 Gazebo X500에서만 2 m 비행 실습")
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
