#!/usr/bin/env python3
"""X500 SITL telemetry display and launcher for local Python flight scripts."""
import argparse
from pov import Cameras
import csv
import json
import math
import os
import secrets
import shlex
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SYSTEM_DIR = Path(__file__).resolve().parent
BUNDLE_DIR = SYSTEM_DIR.parent
# Standalone flights and the monitor share the guard in the top-level folder.
sys.path.insert(1, str(BUNDLE_DIR))

import sitl_guard
import stop_x500_live

PAGE = Path(__file__).with_name("x500_live.html")
MAX_SCRIPT_BYTES = 1024 * 1024
MAX_BATCH_ROWS = 2000
TELEMETRY_TIMEOUTS = {"position": 1.0, "status": 2.5, "land": 3.0}


def sample(t, x, y, z, vz, heading, origin):
    """Seconds, north/east cm, up m, climb m/s, heading radians."""
    a, b, c = map(float, origin)
    x, y, z, vz, heading = map(float, (x, y, z, vz, heading))
    return [round(float(t), 6), round(100*(x-a), 5), round(100*(y-b), 5),
            round(c-z, 8), round(-vz, 7), round(heading, 5)]


def convert(folder):
    """Read the four CSVs exported from a single X500 hover ULog."""
    def read(topic):
        paths = list(folder.glob("*_" + topic + "_0.csv"))
        if len(paths) != 1:
            raise ValueError(f"Expected one {topic} CSV in {folder}")
        with paths[0].open(encoding="utf-8-sig", newline="") as f:
            return paths[0].name.removesuffix("_"+topic+"_0.csv"), list(csv.DictReader(f))
    files = [read(k) for k in ("vehicle_local_position", "vehicle_status",
                              "vehicle_land_detected", "trajectory_setpoint")]
    if len(set(k for k, _ in files)) != 1:
        raise ValueError("CSV names must share a log prefix")
    p, status, land, sp = [v for _, v in files]
    t0 = next(int(r["armed_time"]) for r in status if int(r["armed_time"]) > 0)

    def sec(row):
        return (int(row["timestamp"])-t0)/1_000_000

    def event(rows, key, val, after):
        return next(sec(r) for r in rows if sec(r) > after and int(r[key]) == val)
    lift = event(land, "ground_contact", 0, 0)
    auto = event(status, "nav_state", 18, lift)
    touch = event(land, "ground_contact", 1, lift)
    disarm = event(status, "arming_state", 1, touch)
    goals = {tuple(float(r[f"position[{i}]"]) for i in range(3))
             for r in sp if 0 <= sec(r) < auto}
    if len(goals) != 1 or not lift < auto < touch < disarm:
        raise ValueError("Expected one fixed 2 m hover mission")
    x, y, z = goals.pop()
    origin = (x, y, z+2)
    rows = []
    counters = set()
    for r in p:
        if sec(r) < 0:
            continue
        if not all(int(r[k]) for k in ("xy_valid", "z_valid", "v_z_valid")):
            raise ValueError("Invalid position or velocity")
        counters.add((r["xy_reset_counter"], r["z_reset_counter"]))
        rows.append(sample(sec(r), *(float(r[k]) for k in ("x","y","z","vz","heading")), origin))
    if len(counters) != 1 or not rows or any(a[0] >= b[0] for a,b in zip(rows, rows[1:])):
        raise ValueError("Position reset or non-increasing timestamps")
    return dict(name=files[0][0]+".ulg", reference="setpoint", rows=rows,
                events=dict(lift=lift, auto=auto, touch=touch, disarm=disarm))


class Monitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.samples = threading.Condition(self.lock)
        self.last = {}
        self.armed = None
        self.disarmed = False
        self.disarmed_stamp = 0
        self.preflight = None
        self.gcs_lost = None
        self.landed = False
        self.nav_state = None
        self.failsafe = None
        self.offboard = False
        self.target_z = None
        self.ground = None
        self.origin = None
        self.run = 0
        self.active = False
        self.events = {}
        self.rows = []
        self.issue = "Waiting for the pre-arm position."
        self.name = "X500 SITL"

    def update(self, topic, msg):
        with self.lock:
            now = time.monotonic()
            if topic == "target":
                z = float(msg.position[2])
                self.target_z = z if math.isfinite(z) else None
                return
            self.last[topic] = now
            if topic == "status":
                self.preflight = getattr(msg, "pre_flight_checks_pass", None)
                self.gcs_lost = getattr(msg, "gcs_connection_lost", None)
                self.disarmed = msg.arming_state == 1
                armed = msg.arming_state == 2
                self.nav_state = msg.nav_state
                self.failsafe = msg.failsafe
                self.offboard = self.nav_state == 14
                if not armed or not self.offboard:
                    self.target_z = None
                if armed and self.armed is False:
                    self.run += 1
                    self.rows, self.events = [], {}
                    # DDS can synchronize message timestamps while armed_time stays on PX4's boot clock.
                    self.t0 = msg.timestamp
                    if 0 < self.disarmed_stamp <= msg.armed_time <= self.t0:
                        self.t0 = msg.armed_time
                    self.name = time.strftime("SITL %Y-%m-%d %H-%M-%S")
                    self.active = self.ground is not None and now-self.ground[2] < 1
                    self.issue = "" if self.active else "Pre-arm position unavailable. Waiting for the next flight."
                    if self.active:
                        self.origin, self.resets, _ = self.ground
                    self.ground = None
                elif armed and self.armed is None:
                    self.issue = "Connected during flight. Recording starts at the next arming."
                if not armed:
                    self.disarmed_stamp = msg.timestamp
                self.armed = armed
                if self.active:
                    if msg.nav_state == 18:
                        self.mark("auto", msg.timestamp)
                    if not armed:
                        self.mark("disarm", msg.timestamp)
                        self.active = False
                        self.samples.notify_all()
                    if msg.failsafe:
                        self.issue = "PX4 failsafe detected."
            elif topic == "land":
                self.landed = msg.landed
                if self.active and not msg.ground_contact:
                    self.mark("lift", msg.timestamp)
                elif self.active and "lift" in self.events:
                    self.mark("touch", msg.timestamp)
            else:
                valid = (msg.xy_valid and msg.z_valid and msg.v_z_valid and
                         all(map(math.isfinite, (msg.x,msg.y,msg.z,msg.vz,msg.heading))))
                resets = (msg.xy_reset_counter, msg.z_reset_counter)
                if self.armed is False and self.landed and valid:
                    self.ground = ((msg.x,msg.y,msg.z), resets, now)
                    if not self.run:
                        self.issue = ""
                if not self.active:
                    return
                t = (msg.timestamp-self.t0)/1e6
                if t < 0 or (self.rows and t == self.rows[-1][0]):
                    return
                if (not valid or resets != self.resets or (self.rows and t < self.rows[-1][0])
                        or len(self.rows) >= 120000):
                    self.active = False
                    self.samples.notify_all()
                    self.issue = "Recording stopped. Check the position, timestamps, or sample limit."
                    return
                row = sample(t,msg.x,msg.y,msg.z,msg.vz,msg.heading,self.origin)
                target = None
                if self.offboard and self.target_z is not None:
                    target = round(float(self.origin[2]) - self.target_z, 6)
                self.rows.append([*row, target])
                self.samples.notify_all()

    def mark(self, key, stamp):
        if stamp >= self.t0:
            self.events.setdefault(key, (stamp-self.t0)/1e6)

    def snapshot(self, run, start, limit=None):
        with self.lock:
            now = time.monotonic()
            ages = {key: round(now - self.last[key], 1) if key in self.last else None
                    for key in TELEMETRY_TIMEOUTS}
            stale = [key for key, timeout in TELEMETRY_TIMEOUTS.items()
                     if key not in self.last or now - self.last[key] > timeout]
            if self.run != run or not 0 <= start <= len(self.rows):
                start = 0
            stop = min(start + limit, len(self.rows)) if limit is not None else len(self.rows)
            return dict(run=self.run, start=start, rows=self.rows[start:stop],
                        more=stop < len(self.rows), ages=ages,
                        events=dict(self.events), name=self.name, reference="prearm",
                        active=self.active, issue=self.issue, stale=stale,
                        preflight=self.preflight, gcsLost=self.gcs_lost, armed=self.armed,
                        navState=self.nav_state, failsafe=self.failsafe,
                        landed=self.landed if "land" in self.last else None)

    def launch_error(self):
        state = self.snapshot(-1, 0, limit=0)
        if state["stale"]:
            topics = ", ".join(f"{key} ({state['ages'][key]} s)" if state['ages'][key] is not None
                               else f"{key} (missing)" for key in state["stale"])
            return "Waiting for fresh PX4 data: " + topics + ". Check simulation speed and DDS."
        return "Wait for the position of a landed, disarmed X500."

    def ready_to_launch(self):
        with self.lock:
            now = time.monotonic()
            return (self.disarmed and self.armed is False and self.landed and self.ground is not None
                    and now - self.ground[2] < 1
                    and now - self.last.get("status", -math.inf) < 2.5
                    and now - self.last.get("land", -math.inf) < 3)


class FlightRunner:
    def __init__(self, monitor):
        self.monitor = monitor
        self.lock = threading.Lock()
        self.stopping = False
        self.process = None
        self.log = None
        self.name = ""
        self.exit_code = None
        self.output = ""

    @staticmethod
    def tail(path):
        with path.open("rb") as stream:
            stream.seek(max(0, os.fstat(stream.fileno()).st_size - 3200))
            return stream.read(3200).decode("utf-8", errors="replace")

    def snapshot(self):
        with self.lock:
            return dict(name=self.name, running=self.process is not None,
                        exitCode=self.exit_code, output=self.tail(self.log) if self.log else self.output)

    def start(self, name, arguments, source):
        if (not name.lower().endswith(".py") or len(name) > 100
                or any(c in name for c in "/\\:") or not name.isprintable()):
            raise ValueError("Choose a valid .py file.")
        try:
            argv = shlex.split(arguments)
            compile(source, name, "exec")
        except SyntaxError as error:
            raise ValueError(f"Python syntax error on line {error.lineno} · {error.msg}") from error
        except ValueError as error:
            raise ValueError("Check the argument quoting or the Python file.") from error
        with sitl_guard.reserve() as slot:
            with self.lock:
                if self.process is not None:
                    raise RuntimeError("A flight script is already running.")
            note = sitl_guard.prepare(self.monitor, argv)
            with self.lock:
                if self.stopping:
                    raise RuntimeError("X500 Live is stopping.")
                sitl_guard.ground(self.monitor)
                self.launch(name, argv, source, slot.fileno(), note)

    def launch(self, name, argv, source, slot_fd, note):
        directory = tempfile.TemporaryDirectory(prefix="x500-flight-")
        script = Path(directory.name) / name
        log = script.with_suffix(".log")
        env = dict(os.environ, PYTHONUTF8="1")
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(BUNDLE_DIR), str(SYSTEM_DIR), env.get("PYTHONPATH"))))
        try:
            script.write_bytes(source)
            with log.open("wb") as output:
                output.write(note.encode())
                output.flush()
                server, child = socket.socketpair()
                with child:
                    env["X500_SCENE_FD"] = str(child.fileno())
                    threading.Thread(target=sitl_guard.serve_check, args=(server,), daemon=True).start()
                    process = subprocess.Popen(
                        [sys.executable, "-u", str(script), *argv], env=env, cwd=BUNDLE_DIR,
                        pass_fds=(slot_fd, child.fileno()), stdin=subprocess.DEVNULL,
                        stdout=output, stderr=subprocess.STDOUT,
                    )
        except OSError:
            directory.cleanup()
            raise
        self.process, self.log, self.name = process, log, name
        self.exit_code, self.output = None, ""
        threading.Thread(target=self.finish, args=(process, directory, log), daemon=True).start()

    def finish(self, process, directory, log):
        exit_code = process.wait()
        with self.lock:
            self.output = self.tail(log)
            self.exit_code, self.process, self.log = exit_code, None, None
        directory.cleanup()


def subscribe(monitor):
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from px4_msgs.msg import TrajectorySetpoint, VehicleLocalPosition, VehicleLandDetected, VehicleStatus
    rclpy.init(args=[])
    node = rclpy.create_node("x500_display")
    target_subscription = None

    def status(msg):
        nonlocal target_subscription
        monitor.update("status", msg)
        # Keep pre-arm Offboard subscriber counts unchanged for the flight script.
        if msg.arming_state == 2 and msg.nav_state == 14:
            if target_subscription is None:
                target_subscription = node.create_subscription(
                    TrajectorySetpoint, "/fmu/in/trajectory_setpoint",
                    lambda target: monitor.update("target", target), qos_profile_sensor_data,
                )
        elif target_subscription is not None:
            node.destroy_subscription(target_subscription)
            target_subscription = None

    node.create_subscription(VehicleStatus, "/fmu/out/vehicle_status_v4", status, qos_profile_sensor_data)
    for key, topic, kind in (
        ("position","vehicle_local_position_v1",VehicleLocalPosition),
        ("land","vehicle_land_detected",VehicleLandDetected)):
        node.create_subscription(kind, "/fmu/out/"+topic,
                                 lambda msg, k=key: monitor.update(k,msg),
                                 qos_profile_sensor_data)
    return rclpy, node


def make_handler(monitor, runner, port, cameras):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    launch_token = secrets.token_urlsafe(32).encode("ascii")
    instance = secrets.token_hex(8)
    html = PAGE.read_bytes().replace(b"<!-- launch-token -->", launch_token)

    class Handler(BaseHTTPRequestHandler):
        # Reuse localhost connections across video frames and telemetry samples.
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True
        timeout = 10

        def reply(self, body, mime, status=200):
            self.send_response(status)
            self.send_header("Content-Type", mime+"; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def json(self, value, status=200):
            self.reply(json.dumps(value, separators=(",", ":"), allow_nan=False).encode(),
                       "application/json", status)

        def stream_positions(self, ident, index):
            # One cursor per viewer. Never hold the ROS lock during network I/O.
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            console_at = 0
            try:
                while True:
                    started = time.monotonic()
                    state = monitor.snapshot(ident, index, MAX_BATCH_ROWS)
                    ident = state["run"]
                    index = state["start"] + len(state["rows"])
                    state["instance"] = instance
                    if started >= console_at or not state["active"]:
                        state["launcher"] = runner.snapshot()
                        console_at = started + .3
                    payload = json.dumps(state, separators=(",", ":"), allow_nan=False)
                    self.wfile.write(b"data: " + payload.encode() + b"\n\n")
                    if not state["active"]:
                        return
                    if state["more"]:
                        continue
                    # Bound rendering demand while retaining every sample. A
                    # heartbeat also carries stale-data warnings if PX4 stalls.
                    remaining = started + 1/60 - time.monotonic()
                    if remaining > 0:
                        time.sleep(remaining)
                    with monitor.samples:
                        monitor.samples.wait_for(
                            lambda: len(monitor.rows) != index or monitor.run != ident
                            or not monitor.active, timeout=.15)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                return

        def stream_video(self, view, after, overlay):
            # Each record has a network-order length and two nanosecond clocks.
            # Grab only the latest frame after each write, never queue a backlog.
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Connection", "close")
            self.end_headers()
            self.connection.settimeout(1.5)
            try:
                while True:
                    frame = cameras.next_frame(view, after, overlay)
                    if not frame:
                        return
                    after, jpg, sim_ns = frame
                    self.wfile.write(struct.pack("!IQQ", len(jpg), after, sim_ns) + jpg)
            except OSError:
                return  # Viewer closed or switched layout.

        def do_GET(self):
            url = urlsplit(self.path)
            if self.headers.get("Host") not in hosts:
                return self.send_error(403)
            if url.path in ("/", "/x500_live.html", "/X500_Monitor.html"):
                return self.reply(html, "text/html")
            if url.path == "/vision":
                if not cameras.survey:
                    return self.json(dict(error=cameras.error or "Vision unavailable"), 503)
                cameras.survey.new_run(monitor.run)
                return self.json(cameras.survey.snapshot())
            if url.path in ("/camera/front", "/camera/down"):
                overlay = parse_qs(url.query).get("overlay") == ["1"]
                view = url.path.rsplit("/", 1)[1]
                try:
                    after = int(parse_qs(url.query).get("after", ["0"])[0])
                except ValueError:
                    return self.send_error(400)
                if cameras.error:
                    return self.json({"error": cameras.error}, 503)
                if parse_qs(url.query).get("stream") == ["1"]:
                    if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                        return self.send_error(403)
                    return self.stream_video(view, after, overlay)
                frame = cameras.next_frame(view, after, overlay)
                if not frame:
                    self.send_response(204)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                stamp, jpg, sim_ns = frame
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                self.send_header("X-Frame", str(stamp))
                self.send_header("X-Sim-Ns", str(sim_ns))
                self.send_header("Content-Length", str(len(jpg)))
                self.end_headers()
                try:
                    self.wfile.write(jpg)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            if url.path == "/launcher":
                return self.json(dict(runner.snapshot(), launchToken=launch_token.decode("ascii")))
            if url.path != "/data":
                return self.send_error(404)
            q = parse_qs(url.query)
            try:
                ident, index = (int(q.get(k, ["-1"])[0]) for k in ("run", "start"))
                limit = max(1, min(int(q["limit"][0]), MAX_BATCH_ROWS)) if "limit" in q else None
            except ValueError:
                return self.send_error(400)
            if q.get("instance", [instance])[0] != instance:
                ident = -1
            if q.get("stream") == ["1"]:
                if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                    return self.send_error(403)
                return self.stream_positions(ident, index)
            result = monitor.snapshot(ident, index, limit)
            if q.get("launcher") != ["0"]:
                result["launcher"] = runner.snapshot()
            self.json(dict(result, instance=instance))

        def do_POST(self):
            # An invalid upload may leave unread request bytes on the socket.
            self.close_connection = True
            url = urlsplit(self.path)
            host = self.headers.get("Host")
            token = self.headers.get("X-Launch-Token", "").encode("utf-8")
            if (host not in hosts or self.headers.get("Origin") != f"http://{host}"
                    or not secrets.compare_digest(token, launch_token)):
                return self.send_error(403)
            if url.path == "/vision/reset":
                if self.headers.get("Content-Length", "0") != "0" or not cameras.survey:
                    return self.send_error(400)
                cameras.survey.reset()
                return self.json(cameras.survey.snapshot())
            if url.path == "/stop":
                if self.headers.get("Content-Length", "0") != "0":
                    return self.send_error(400)
                with runner.lock:
                    if runner.stopping:
                        return self.json(dict(error="Shutdown already in progress."), 409)
                    runner.stopping = True
                try:
                    if stop_x500_live.stop() != 0:
                        raise RuntimeError("Some simulation processes did not exit.")
                except Exception as error:
                    with runner.lock:
                        runner.stopping = False
                    return self.json(dict(error=str(error)), 500)
                try:
                    self.json(dict(stopped=True))
                    self.wfile.flush()
                finally:
                    self.server.stop_requested.set()
                return
            if url.path != "/launch":
                return self.send_error(404)
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self.send_error(400)
            if not 0 < size <= MAX_SCRIPT_BYTES:
                return self.json(dict(error="Choose a nonempty Python file up to 1 MiB."), 400)
            q = parse_qs(url.query)
            self.connection.settimeout(5)
            try:
                source = self.rfile.read(size)
                if len(source) != size:
                    return self.send_error(400)
                runner.start(q.get("name", [""])[0], q.get("args", [""])[0], source)
            except ValueError as error:
                return self.json(dict(error=str(error)), 400)
            except RuntimeError as error:
                return self.json(dict(error=str(error)), 409)
            except OSError:
                return self.json(dict(error="Could not read or run the Python file."), 500)
            self.json(runner.snapshot(), 202)

        def log_message(self, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--csv", type=Path, help="Convert one hover CSV folder to JSON on stdout")
    args = parser.parse_args()
    if args.csv:
        print(json.dumps(convert(args.csv), separators=(",",":"), allow_nan=False))
        return
    monitor = Monitor()
    cameras = Cameras(monitor)
    cameras.start()
    threading.Thread(target=sitl_guard.warm_scene, daemon=True).start()
    handler = make_handler(monitor, FlightRunner(monitor), args.port, cameras)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        server.stop_requested = threading.Event()
        ros, node = subscribe(monitor)
        monitor.node = node
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"X500 · http://127.0.0.1:{args.port}/#live   (Ctrl+C to exit)", flush=True)
        try:
            while not server.stop_requested.is_set() and ros.ok():
                ros.spin_once(node, timeout_sec=0.15)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            node.destroy_node()
            ros.try_shutdown()
        if server.stop_requested.is_set():
            raise SystemExit(42)


if __name__ == "__main__":
    main()
