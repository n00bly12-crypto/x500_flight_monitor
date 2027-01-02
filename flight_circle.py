#!/usr/bin/env python3
"""X500 원형 자동비행 | PX4 v1.18.0 · ROS 2 Humble · Gazebo SITL 전용

실제 비행제어기와 분리한 단일 시뮬레이터에서만 사용한다.
인자 없음 / --check : 상태 읽기만 수행
--preview          : ROS 없이 계획한 좌표 출력
--fly-sitl         : 사전 점검 후 이륙, 시계 방향 한 바퀴, 착륙

기존 x500_hover.py나 별도 비행 노드 없이 실행한다.
"""
import argparse
import math
import subprocess
import sys
import time
from pathlib import Path

HEIGHT = 4.0      # 출발점 기준 상승량 (m)
HALF_GRID = 2.0   # 원의 중심은 출발점 기준 북쪽 2 m, 동쪽 2 m이다.
RADIUS = math.hypot(HALF_GRID, HALF_GRID)
LAP = 33.0        # 한 바퀴 목표 시간 (시뮬레이션 초)
RAMP = 3.0        # 가속과 감속에 각각 사용하는 시간 (s)
DWELL = 5.0       # 비행 전후 공중 정지 시간 (s)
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


def orbit(origin, elapsed):
    """Return NED position, velocity and lap fraction at PX4 time elapsed.
    Start at the southwest corner. Pass floor IDs 1, 3, 2, 4, 1.
    The cosine speed ramps join the cruise with zero acceleration.
    """
    x, y, z = origin
    home = (x, y, z-HEIGHT)
    if elapsed <= 0 or elapsed >= LAP:
        return home, (0.0, 0.0, 0.0), float(elapsed >= LAP)
    t = min(elapsed, LAP-elapsed)
    if t < RAMP:
        u = math.pi*t/RAMP
        speed = (1-math.cos(u))/2
        distance = (t-RAMP*math.sin(u)/math.pi)/2
    else:
        speed = 1.0
        distance = t-RAMP/2
    fraction = distance/(LAP-RAMP)
    if elapsed > LAP/2:
        fraction = 1-fraction
    theta = math.tau*fraction - math.pi/4
    v = RADIUS*math.tau*speed/(LAP-RAMP)
    sn, cs = math.sin(theta), math.cos(theta)
    return ((x+HALF_GRID+RADIUS*sn, y+HALF_GRID-RADIUS*cs, z-HEIGHT),
            (v*cs, v*sn, 0.0), fraction)


def settled(p, goal):
    return (math.hypot(p.x-goal[0], p.y-goal[1]) <= 0.18
            and abs(p.z-goal[2]) <= 0.15
            and math.hypot(p.vx, p.vy) <= 0.15 and abs(p.vz) <= 0.10)


def simulator():
    require(COMMANDER.is_file(), f"로컬 PX4 SITL 실행 파일 없음: {COMMANDER}")
    from system.sitl_guard import check_x500
    check_x500()


def commander(*args):
    # 모드 변경, 시동, 착륙은 로컬 SITL 프로세스에만 요청한다. 강제 시동 금지.
    subprocess.run([str(COMMANDER), *args], check=True, timeout=3)


class CircleFlight:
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
                f"{name} 수신 지연. Gazebo 재생 및 DDS Agent 연결 확인")
        return self.values[key]

    def state(self):
        s = self.read("status")
        require((s.system_id, s.component_id) == (1, 1), "PX4 ID가 1/1이 아닙니다.")
        require(not s.failsafe, "PX4 failsafe 상태입니다.")
        require(not getattr(s, "gcs_connection_lost", False), "QGroundControl 연결이 끊겼습니다.")
        return s

    def position(self):
        p = self.read("pos")
        require(p.xy_valid and p.z_valid and p.v_xy_valid and p.v_z_valid and
                all(map(math.isfinite, (p.x, p.y, p.z, p.vx, p.vy, p.vz))),
                "위치 또는 속도 추정값이 유효하지 않습니다.")
        return p

    def ground_state(self):
        s = self.state()
        require(s.arming_state == DISARMED and self.read("ground").landed,
                "지상에서 시동이 꺼진 상태여야 합니다.")
        return s

    def check_graph(self, own=0):
        for topic, _, _ in self.inputs.values():
            count = self.node.count_publishers("/fmu/out/"+topic)
            require(count == 1, f"{topic} 송신기 {count}개. 단일 SITL 환경만 사용하세요.")
        for topic in (CONTROL, TARGET):
            require(self.node.count_publishers(topic) == own and
                    self.node.count_subscribers(topic) == 1,
                    f"{topic} 연결 수 오류. 중복 제어 노드와 DDS 연결을 확인하세요.")

    def prepare(self, fly):
        print("Gazebo x500_0 확인 | ROS 2 및 PX4 연결 대기")
        deadline = CLOCK()+12
        while True:
            self.spin(0.4)
            missing = [name for name, _, _ in self.inputs.values()
                       if not self.node.count_publishers("/fmu/out/"+name)]
            if not missing and len(self.seen) == 3 and all(
                    self.node.count_subscribers(t) for t in (CONTROL, TARGET)):
                break
            if CLOCK() >= deadline:
                raise RuntimeError(f"ROS 2 연결 시간 초과. 송신기 미발견 {missing}, 수신 항목 {list(self.seen)}")
        self.spin(0.6)
        self.check_graph()
        s = self.ground_state()
        self.position()
        print(f"지상 점검 | nav_state={s.nav_state} preflight={s.pre_flight_checks_pass}")
        # 이전 비행 종료 후 Offboard가 남아 있을 때만 지상에서 Hold 복귀.
        if fly and s.nav_state in (OFFBOARD, LAND):
            print("이전 비행 모드가 남아 있어 SITL Hold 복귀 요청")
            commander("mode", "auto:loiter")
            self.spin(0.5)
        if not fly and s.nav_state != HOLD:
            raise RuntimeError(f"현재 모드 {s.nav_state}. QGroundControl에서 Hold로 전환한 뒤 재점검하세요.")
        deadline = CLOCK()+8
        while True:
            s = self.ground_state()
            if s.nav_state == HOLD and s.pre_flight_checks_pass:
                break
            if CLOCK() > deadline:
                require(s.nav_state == HOLD,
                        f"현재 모드 {s.nav_state}. QGroundControl에서 Hold로 전환하세요. "
                        "점검 모드에서는 기체 설정을 바꾸지 않습니다.")
                raise RuntimeError("preflight=False. QGroundControl 상단의 비행 준비 경고 확인")
            self.spin(0.1)
        self.check_graph()
        p = self.position()
        self.origin = (p.x, p.y, p.z)
        self.resets = (p.xy_reset_counter, p.z_reset_counter)
        print("지상 점검 통과 | Hold, disarmed, preflight=True")

    def pulse(self, goal=None, velocity=None):
        s, p = self.state(), self.position()
        require(self.resets == (p.xy_reset_counter, p.z_reset_counter), "위치 추정 원점이 변경됐습니다.")
        x, y, z = self.origin
        require(math.hypot(p.x-x-HALF_GRID, p.y-y-HALF_GRID) < RADIUS+0.8
                and -0.5 < z-p.z < HEIGHT+0.8, "계획한 비행 범위를 벗어났습니다.")
        stamp = self.node.get_clock().now().nanoseconds // 1000
        self.beat.publish(self.msg.OffboardControlMode(timestamp=stamp, position=True))
        if goal is not None:
            require(s.nav_state == OFFBOARD, "Offboard 모드 이탈")
            sp = self.msg.TrajectorySetpoint()
            sp.timestamp = stamp
            sp.position = list(goal)
            sp.velocity = list(velocity) if velocity is not None else [math.nan]*3
            sp.acceleration = sp.jerk = [math.nan]*3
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
        require(s.nav_state == HOLD and s.pre_flight_checks_pass, "Hold 상태에서 사전 점검 재확인 필요")
        commander("mode", "offboard")
        deadline = CLOCK()+4
        while self.ground_state().nav_state != OFFBOARD:
            require(CLOCK() < deadline, "PX4가 Offboard 전환을 승인하지 않았습니다.")
            self.pulse()
        # 시동 전에는 지상 위치 유지. 시동 확인 후에만 상승 목표를 보낸다.
        for _ in range(12):
            self.pulse(self.origin)
        self.check_graph(1)
        s = self.ground_state()
        require(s.nav_state == OFFBOARD and s.pre_flight_checks_pass, "시동 전 점검 미통과")

    def follow(self):
        home = orbit(self.origin, 0)[0]
        phase = "takeoff"
        deadline = CLOCK()+50
        stable = None
        airborne = False
        last = self.position().timestamp
        report = 0
        print(f"[1/3] {HEIGHT:g} m 이륙 및 안정화")
        while True:
            require(CLOCK() < deadline, f"{phase} 시간 초과")
            p = self.position()
            require(self.state().arming_state == ARMED, "비행 중 시동 해제 감지")
            landed = self.read("ground").landed
            require(not (airborne and landed), "예상하지 못한 접지")
            airborne |= not landed
            gap = p.timestamp-last
            require(0 <= gap <= 500000, "PX4 위치 데이터 시간 불연속")
            last = p.timestamp

            if phase == "orbit":
                elapsed = (last-start)*1e-6
                goal, velocity, fraction = orbit(self.origin, elapsed)
                error = math.hypot(p.x-goal[0], p.y-goal[1])
                require(error < 0.85 and abs(p.z-home[2]) < 0.55,
                        "원형 경로 추종 오차 초과. 현재 위치에서 착륙 요청")
                if fraction >= report:
                    print(f"경로 진행 {fraction:.0%} | 수평 추종 오차 {error:.2f} m")
                    report += 0.125
                self.pulse(goal, velocity)
                if elapsed >= LAP:
                    phase = "return"
                    deadline = CLOCK()+35
                    stable = None
                    print("[3/3] 출발점 상공에서 안정화")
                continue

            if not airborne or not settled(p, home) or gap > 250000:
                stable = None
            elif stable is None:
                stable = last
            self.pulse(home)
            if stable is not None and last-stable >= DWELL*1e6:
                if phase == "return":
                    print("출발점 복귀 및 호버링 확인")
                    return
                phase = "orbit"
                start = self.position().timestamp
                deadline = CLOCK()+3*LAP+10
                print(f"[2/3] 반지름 {RADIUS:.2f} m, 시계 방향 한 바퀴 ({LAP:g} s)")

    def finish(self, attempted):
        if attempted:
            print("SITL 착륙 요청")
            commander("land")
            deadline = CLOCK()+35
            while True:
                self.spin(0.1)
                if (self.read("status").arming_state == DISARMED and self.read("ground").landed):
                    print("Landed and disarmed")
                    break
                require(CLOCK() < deadline, "착륙 확인 시간 초과. PX4 콘솔에서 상태 확인 필요")
        s = self.ground_state()
        if s.nav_state in (OFFBOARD, LAND):
            commander("mode", "auto:loiter")
            deadline = CLOCK()+4
            while self.ground_state().nav_state != HOLD:
                require(CLOCK() < deadline, "지상 Hold 복귀 미확인")
                self.spin(0.1)
            print("Hold restored")

    def fly(self):
        attempted = False
        try:
            self.enter_offboard()
            attempted = True
            commander("arm")
            until = CLOCK()+3
            while self.state().arming_state != ARMED:
                require(CLOCK() < until, "시동 승인 시간 초과")
                self.pulse(self.origin)
            self.follow()
        finally:
            self.finish(attempted)
        print("원형 비행 완료")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--check", action="store_true", help="읽기 전용 점검 (기본)")
    opts.add_argument("--preview", action="store_true", help="경로 미리보기")
    opts.add_argument("--fly-sitl", action="store_true", help="Gazebo X500 한 대로 실습")
    args = parser.parse_args()
    require(0 < RAMP < LAP/2 and RADIUS > 0 and HEIGHT > 0, "경로 설정 확인")
    if args.preview:
        print("Clockwise | time (s), north (m), east (m), height (m), speed (m/s)")
        passes = [RAMP/2 + (LAP-RAMP)*i/4 for i in (1, 2, 3)]
        for t in sorted(set([LAP*i/12 for i in range(13)] + passes)):
            (x,y,z), v, _ = orbit((0., 0., 0.), t)
            print(f"{t:5.1f}  {x:6.2f}  {y:6.2f}  {-z:5.2f}  {math.hypot(*v):5.2f}")
        return
    simulator()
    # The example uses scalar math. Avoid a CPU burst during NumPy import.
    import os
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.signals import SignalHandlerOptions
    from px4_msgs import msg
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("x500_circle_sitl")
    try:
        mission = CircleFlight(rclpy, node, msg, qos_profile_sensor_data)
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
        print("실행 중단 |", exc or "사용자 중단", file=sys.stderr)
        sys.exit(1)
