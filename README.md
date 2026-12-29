# X500 Live v0.4.0

English · [한국어](README.ko.md)

X500 Live is a Windows launcher and browser dashboard for a PX4 X500 software-in-the-loop simulation. The Python bridge connects ROS 2 telemetry to the dashboard. The monitor displays the 3D trajectory, horizontal track, relative altitude, vertical speed, horizontal offset, and time airborne.

**Start here** · [Replay a sample flight](#replay-a-sample-flight) → [Run live](#run-live) · [Try Vision Replay](#vision-replay-v040) · [Understand Offboard and flight phases](#offboard-control-and-flight-phases)

> Use a Git checkout for the dashboard and live flight tools. The ZIP includes the guides and sample data.

## Replay a sample flight

1. Download [X500_Monitor.html](X500_Monitor.html) and the [synthetic 2 m hover log](docs/examples/synthetic-2m-hover.json). Use GitHub’s **Download raw file** button on each file page.
2. Open the HTML in a browser, choose **Open Log**, and select the JSON file.
3. Enable **2 m Hover Check** and use the timeline to inspect the climb, hover, and landing.

This generated example has 170 position samples. The event times are scripted so you can check the replay controls without launching PX4 or Gazebo.

| Time since arming | What you should see |
| --- | --- |
| 2 s | Lift-off marker and the start of the climb. |
| 6–11 s | The altitude stays near 2 m. The hover check evaluates this interval once you reach Auto Land. |
| 11 s | Auto Land marker. **Hover Check** reports **Passed** when enabled. |
| 15 s / 17 s | Touchdown and disarm markers. |

For a live flight, use **Export Log** to save your own telemetry, then open that JSON using the same steps.

## Vision Replay (v0.4.0)

Open [X500_Monitor.html](X500_Monitor.html), expand **Vision Replay**, and select **Load ArUco Demo**. The embedded clip works offline. Play or scrub to see ID 7 and its corners, or select a detection event to jump to its timestamp.

The clip loses the marker at 3.55 s and reacquires it at 4.85 s. The panel clears the overlay when the displayed frame has no current detection. **Open Video** and **Open Detections** accept a matching custom pair.

The [synthetic clip, timestamped JSON, and OpenCV generator](vision_demo/README.md) are available separately.

## Run live

1. Set up WSL Ubuntu 22.04 with ROS 2 Humble, the PX4 ROS message workspace at `~/px4_ros2_ws`, PX4-Autopilot with Gazebo, and Micro XRCE-DDS Agent. The launcher can open QGroundControl if its AppImage is installed in the Ubuntu home folder.
2. Keep the launcher, HTML, Python bridge, and shell supervisor together. Run `Start_X500_Live.cmd`.
3. Choose a trusted Python flight script in the monitor. The included `x500_hover.py` exposes separate **Preflight Check** and **Start SITL Flight** buttons. Use the launcher with a simulator isolated from real flight controllers.
4. Open **Phase Log** to review and download the observed transitions. Use **Export Log** to save the sampled flight data for replay.

Live telemetry and script launch require the local bridge.

## Offboard control and flight phases

PX4’s **Offboard mode** lets the selected ROS 2 flight script send position targets. In the included hover exercise, `OffboardControlMode` provides the heartbeat and selects position control, while `TrajectorySetpoint` carries the target. The script streams the heartbeat before requesting Offboard and waits for PX4 to confirm `nav_state = 14`. It keeps the starting north and east coordinates and subtracts 2 m from the Down coordinate to command a climb.

| Where to look | What it tells you |
| --- | --- |
| **Observed Flight Phase** | The live panel combines PX4 navigation mode, arming, landed and failsafe status with recent position samples. It can show **Offboard active** before arming. After lift-off it describes motion, such as **Climbing**, **Holding position**, or **Moving in flight**, while PX4 can still be in Offboard. **Landing** reflects PX4 reporting Auto Land (`navState = 18`) while airborne. |
| **Phase Log** | Records changes the browser observes, including recognized transitions to Hold, Offboard, and Auto Land. Its timestamps come from the browser clock. **Export Log** saves the sampled flight telemetry for replay. |
| **3D Flight Path** | The phase badge follows the selected sample and recorded events, such as lift-off and touchdown. On live captures, the subtitle can read `ARMED` during Offboard. A setpoint-based replay labels the pre-landing interval `OFFBOARD` by convention. Use the observed phase and Phase Log for live mode transitions. |
| **2 m Hover Check** | A separate review of the five seconds before Auto Land. It checks altitude within ±20 cm of 2 m and horizontal offset within 35 cm, with enough samples to cover the interval. The 3D badge can show **Hovering** as soon as one sample meets the position limits. |

The selected script owns the mission state machine. The included hover script checks that the X500 is on the ground, disarmed, and ready in Hold, then enters Offboard, arms, and climbs. It requests landing after five continuous seconds within the hover limits while airborne. It confirms landing and disarming, then restores Hold. Selecting a different script changes the mission sequence while the dashboard continues to observe PX4 telemetry and movement.

See [the hover script](x500_hover.py), [the telemetry bridge](x500_display.py), and [the dashboard](X500_Monitor.html) for the implementation.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The monitor is waiting for PX4 telemetry | Check that Gazebo PX4 SITL and the Micro XRCE-DDS Agent are running and that the ROS 2 workspace is sourced. |
| Preflight is pending or QGroundControl is disconnected | Read the preflight message in QGroundControl and confirm the simulator is landed and disarmed in Hold before starting the exercise. |
| A saved live log opens without a hover result | Enable **2 m Hover Check** and seek past the Auto Land marker. The review needs the position samples from the preceding five seconds. |

## Project files

| Path | Role |
| --- | --- |
| [Start_X500_Live.cmd](Start_X500_Live.cmd) | Windows entry point for live mode. |
| [start_x500_live.sh](start_x500_live.sh) | WSL supervisor for the DDS agent and Python bridge. |
| [x500_display.py](x500_display.py) | ROS 2 telemetry bridge and local flight script launcher. |
| [X500_Monitor.html](X500_Monitor.html) | Live dashboard and JSON replay viewer. |
| [x500_hover.py](x500_hover.py) | 2 m SITL hover exercise, including preflight and landing checks. |

See [DEVELOPMENT.md](DEVELOPMENT.md) for the decisions and verification behind the current release.
