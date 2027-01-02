# X500 Live v0.7.0

English · [한국어](README.ko.md)

Fly a simulated PX4 X500 from Windows. The browser shows live front and downward Gazebo cameras beside the 3D flight path and horizontal track.

> [!IMPORTANT]
> **Use Stop X500 Live in the upper right before closing the dashboard.**
> Closing the tab leaves the simulation running. For a normal shutdown, wait for landing and disarm, export any logs you want, press **Stop X500 Live** once and wait for **Stopped**. A new session can otherwise reconnect to an old world or find its ports occupied.

[Camera performance since v0.5.0](#performance)

## Survey ArUco markers

**X500 Vision default camera model** — Both cameras use 640 × 480, 65° horizontal FOV and a 30 FPS target. This matches Vision’s estimated 4:3 profile without a measured webcam calibration. The pinhole model assumes zero distortion, a focal length of about 502.3 px and a principal point at (319.5, 239.5). Mounts and field marker sizes are unchanged. The 480 × 270 benchmarks refer to earlier builds.

Front and Down show camera-to-marker range in meters. X points right, Y down and Z forward in each camera. E and N are field coordinates in meters. Floor range uses the camera ray and simulated floor height with a synchronized pose. The upright markers and frames without pose use known square size (0.70 m upright, 0.50 m floor). Field coordinates wait for pose. Pixel centers remain on the video.

### Reading metric coordinates

The camera center is the origin. X points right, Y down in the image and Z forward through the lens. All three are in meters.

![A camera points straight down. Depth is 4 m and horizontal offset is 1 m, giving a 4.12 m range.](docs/marker-distance.svg)

For a camera pointing straight down at level ground, **R** is the horizontal offset and **Z** is the camera height above the marker plane. **D** is the range shown beside the marker ID.

$$
R = \sqrt{X^2 + Y^2} = \sqrt{0.60^2 + 0.80^2} = 1.00\,\mathrm{m}
$$

$$
D = \sqrt{X^2 + Y^2 + Z^2} = \sqrt{1^2 + 4^2} = \sqrt{17}\,\mathrm{m} \approx 4.12\,\mathrm{m}
$$

At (X, Y, Z) = (0.60, 0.80, 4.00) m, the marker is **1 m off center** even though the range is **4.12 m**. For alignment, use R and the signs of X and Y. If the camera tilts, transform the coordinates into the ground frame before interpreting horizontal distance or height.

In X500 Live, the downward camera sits 0.137 m below the vehicle origin. With a level vehicle origin at field Z = 4.000 m and a marker plane at 0.017 m, camera depth is **3.846 m**. Field E and N are map coordinates.

Choose **Stacked** to process both Gazebo cameras. **ArUco survey** counts floor IDs 1–4. West-facing IDs 5 and 6 share the grid center at E 6 m, N −2 m. Their centers are 2 m and 4 m above ground respectively. Neither counts toward the floor survey. Select **Expand** to see the [field layout](docs/ArUco_field.svg) and coordinates.

The [square](flight_square.py) and [circle](flight_circle.py) pass over the same four waypoints at 4 m. PX4 position control flies the route. Detection is observational. See the [v0.7.0 development log](DEVELOPMENT.md#aruco-07) for UI changes and test coverage.

### v0.7.0 screenshots

![Front camera showing ID 6 above ID 5, downward camera showing ID 1, and the shared 5/6 position on the survey map.](docs/screenshots/dashboard-v070-56.png)

Offline preview using Gazebo stills. For a physical webcam, use [X500 Vision](https://github.com/n00bly12-crypto/x500_vision/blob/main/README.md) with `--field` and the correct physical marker sizes.

### Earlier v0.7.0 screenshots · ID 7 layout

This earlier ID 7 camera-only Gazebo preview ran without PX4, so the dashboard shows a telemetry warning.

![Dashboard showing ID 7 ahead and ID 1 below](docs/screenshots/dashboard-v070.png)

<details><summary>Expanded map with four confirmed floor markers and the upright target</summary>

![Expanded map with four confirmed floor markers and the upright target](docs/screenshots/top-view-v070.png)

</details>

<details><summary>Detection and loss events with simulation times and estimated positions</summary>

![Detection and loss events with simulation times and estimated positions](docs/screenshots/history-v070.png)

</details>

## Run live

Use an isolated simulator with no real flight controller connected. **First time here?** Read [How the simulation works](#how-the-simulation-works) and [Check your environment](#check-your-environment). The launcher starts installed components. Cloning X500 Live alone does not install them. For [offline replay](#replay-a-sample-flight), a browser, the HTML file and a JSON log are enough.

Clone the latest code from `main` in PowerShell. GitHub source ZIPs omit the runnable files.

    git clone https://github.com/n00bly12-crypto/x500_live.git
    cd x500_live
    .\start_x500_live.cmd

Wait for live telemetry and **2/2 LIVE**. Choose [flight_hover.py](flight_hover.py), run **Preflight Check**, then use **Start SITL Flight** when ready. The hover exercise targets 2 m and requests landing. [Circle](flight_circle.py) and [square](flight_square.py) exercises are also included.

## How the simulation works

In the 2 m hover exercise, **Python chooses the target, PX4 controls the aircraft, and Gazebo simulates what happens next.** ROS 2 carries the commands and measurements between the Python programs and PX4. The browser displays the result and lets you start or stop the local session.

```mermaid
flowchart LR
    UI["Browser"] -->|"Launch request"| Bridge["X500 Live Python server"]
    Bridge -->|"Start script"| Script["Python mission"]
    Script -->|"Offboard targets"| ROS["ROS 2 + px4_msgs"]
    ROS <-->|"DDS"| Agent["Micro XRCE-DDS Agent"]
    Agent <-->|"UDP 8888"| PX4["PX4 SITL"]
    PX4 -->|"Motor commands"| GZ["Gazebo X500"]
    GZ -->|"Sensors and clock"| PX4
    ROS -->|"Flight telemetry"| Bridge
    GZ -->|"Camera images via Gazebo Transport"| Bridge
    Bridge -->|"JSON and JPEG over localhost"| UI
    QGC["QGroundControl"] <-->|"MAVLink"| PX4
```

**Video and flight data take different paths.** Seeing both cameras confirms that Gazebo is sending images. It does not confirm that ROS 2 is receiving PX4 status. If the world clock itself stalls, both paths can fall behind because PX4 advances with simulation time.

### Live environment

| Component | Role in X500 Live | What to prepare |
| --- | --- | --- |
| Windows, PowerShell and Git | [The launcher](start_x500_live.cmd) starts the Linux processes and opens the dashboard. Git retrieves the runnable files. | Run the CMD from the complete checkout. Keep its Python, HTML and shell files together. |
| WSL 2 and Ubuntu 22.04 | WSL runs Linux on Windows. Ubuntu hosts the simulator, ROS 2, flight scripts and local server. | The launcher explicitly selects the distribution named `Ubuntu-22.04`, even if another distribution is the default. Paths beginning with `~/` refer to that Ubuntu user's home. |
| ROS 2 Humble and `rclpy` | ROS 2 lets programs exchange messages on named topics. Its Python library lets the mission publish targets and the monitor subscribe to vehicle state. | The supervisor loads `/opt/ros/humble/setup.bash`. |
| `px4_msgs` | Defines the fields and types shared by PX4 and Python, including position, landing state and setpoints. | Build matching messages in `~/px4_ros2_ws`. The launcher sources `install/setup.bash` there. This monitor expects `vehicle_status_v4` and `vehicle_local_position_v1`. |
| Micro XRCE-DDS Agent | Connects PX4's internal DDS client to ROS 2 so commands and telemetry can cross between them. | Put `MicroXRCEAgent` on Ubuntu's PATH. The supervisor starts it on UDP 8888 when free. Check any existing listener before starting another agent. |
| PX4 SITL | Software-in-the-loop runs the autopilot on the computer. PX4 checks readiness, estimates position and converts targets into motor commands. | Use `~/PX4-Autopilot` with SITL build dependencies. [The field launcher](system/launch_field.sh) runs `make px4_sitl` if the binary or Gazebo setup is missing. The scripts also use the local `px4-commander` executable. |
| Gazebo Harmonic | Simulates X500 motion, sensors, world time and both cameras. The server runs without a separate 3D window. | Install `gz sim`, the OGRE renderer and PX4's X500 model and world resources. [pov_world.py](system/pov_world.py) builds a temporary camera world. |
| Python 3 and image libraries | [pov.py](system/pov.py) uses Gazebo Transport to receive images, NumPy to read pixels and OpenCV to encode JPEGs. | Ubuntu's `python3` must import `gz.transport13`, `gz.msgs10.image_pb2`, `numpy` and `cv2`. The launcher checks camera packages even if you later select Flight. |
| QGroundControl | Shows PX4 preflight messages and maintains the ground-station connection over MAVLink. The bundled missions check for a lost connection. | Connect it to SITL or place the executable at `~/QGroundControl-x86_64.AppImage` for automatic startup. |
| WSLg and graphics driver | WSLg displays Linux GUI applications and can give Gazebo access to the Windows GPU. CPU rendering can slow the simulation clock. | Prefer GPU acceleration for two cameras. See [Performance](#performance) for the renderer check. |
| Browser and local server | [x500_live.py](system/x500_live.py) serves the dashboard, runs selected scripts and supplies telemetry and frames. | Open the launcher's local URL, normally `http://127.0.0.1:8765/#live`. It checks ports 8765–8774. Opening the HTML file directly starts offline mode. |

### Check your environment

The reference installation used PX4 **v1.18.0**, Gazebo Sim **8.16.0** (Harmonic), Python **3.10.12**, OpenCV **5.0.0** and NumPy **2.2.6**. These are tested versions, not minimum versions. Keep PX4 and the ROS 2 message definitions compatible.

From the checkout in **PowerShell**, check the distribution name and compare the PX4 source and build versions. [check_version.cmd](system/check_version.cmd) reports Ubuntu, ROS 2 and PX4. It does not test the camera or start a flight.

```powershell
wsl -l -v
.\system\check_version.cmd --no-pause Ubuntu-22.04
wsl -d Ubuntu-22.04
```

In the **Ubuntu shell** that opens, check the same paths and imports used at launch. Each command lookup should print a path. The last line should print `Imports OK`.

```bash
source /opt/ros/humble/setup.bash
source ~/px4_ros2_ws/install/setup.bash
command -v gz MicroXRCEAgent make flock ss pgrep
gz sim --versions
ros2 pkg prefix px4_msgs
python3 -c "import rclpy, px4_msgs.msg, gz.transport13, gz.msgs10.image_pb2, cv2, numpy, gz.msgs10.pose_v_pb2; from cv2.aruco import ArucoDetector, generateImageMarker; print('Imports OK')"
```

If video works but telemetry is missing, check the agent and the following topics **while X500 Live is running** in the same sourced Ubuntu shell.

```bash
ros2 topic list | grep -E '^/fmu/out/(vehicle_status_v4|vehicle_local_position_v1|vehicle_land_detected)$'
```

All three names should appear. Topic discovery alone cannot confirm fresh data. Check the dashboard for delay warnings and run **Preflight Check** before starting the exercise.

## Button guide

| Button | What happens |
| --- | --- |
| **Choose Python File** | Select a trusted SITL script. The bridge runs Python locally in WSL. The available buttons depend on the options the script declares. |
| **Preflight Check** | Runs the selected script with `--check`. The included scripts verify simulator status and the target without arming. Resolve any failure before proceeding. |
| **Start SITL Flight** | Runs `--fly-sitl`. The script can switch to Offboard, arm and take off. Monitor the flight through landing and disarm. |
| **Stacked / Front / Down / Flight** | Show both cameras, one camera, or just the flight views. Unused camera subscriptions expire when no viewer needs them. |
| **Camera Replay / Return to Live** | Review up to 15 seconds of visible feeds. The simulation keeps running. Return to live video before launching a script. |
| **Flight Data / Export Log** | Expand the graphs and save telemetry as JSON. Video stays in browser memory and clears on refresh. |
| **Stop X500 Live** | Immediately ends the local session, including the active script, owned PX4 SITL, Gazebo, QGroundControl, monitor and managed DDS agent. It does not command a landing or control real hardware. |

If shutdown is unconfirmed, check the displayed error and verify the local processes before restarting. The browser and Ubuntu stay open. The Stop button requires a live connection.

When landed and disarmed, the launcher can request Hold from Offboard or Land before a check or flight. It requires fresh telemetry and checks for competing controllers before changing mode. It never forces disarm.

## Performance

### v0.6.0 — 30 FPS camera performance

X500 Live v0.6.0 targets **30 FPS per camera** at 480 × 270. The two cameras averaged 29.99 FPS with inline JPEGs. The [original 20 FPS build](https://github.com/n00bly12-crypto/x500_live/tree/3307c72b9f72d9599884b9cd5a794716b4b7bf52) remains available by commit.

In five comparisons at a 30 FPS target, inline JPEGs reduced the **mean flight peak from 86.44 to 57.30 ms (34%)**. Each flight peak is the longest browser image load interval on either camera. The highest per-run 95th percentile stayed at 36.5 ms. The main gain was fewer long interruptions.

![30 FPS camera performance](docs/performance/30fps/history.png)

[All 57 flights (CSV)](docs/performance/30fps/history.csv) · [Optimization log and machine learning implications](DEVELOPMENT.md#transport-30) · [Test report (EN)](docs\performance\30fps/report.md) · [Per-camera timings (CSV)](docs\performance\30fps/timings.csv)

At widths of 1100 CSS pixels and above, **Flight Script** sits to the right of the cameras and plots. **Camera Replay** and **Flight Data** expand across the bottom. Narrower windows stack the controls below the cameras.

If both cameras stall, try **Flight** and check `grep GL_RENDERER ~/.gz/rendering/ogre.log` in Ubuntu. The tested GPU path reported D3D12. For manual Gazebo tools, first run `export GZ_PARTITION=x500_live_$(id -u)`. Rebuild with `make px4_sitl` inside PX4-Autopilot after changing PX4 source.

## Replay a sample flight

1. Download [x500_live.html](system/x500_live.html) and the [synthetic 2 m hover log](docs/examples/synthetic-2m-hover.json). Use GitHub’s **Download raw file** button on each file page.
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

## Offboard control and flight phases

PX4’s **Offboard mode** lets the selected ROS 2 flight script send position targets. In the included hover exercise, `OffboardControlMode` provides the heartbeat and selects position control, while `TrajectorySetpoint` carries the target. The script streams the heartbeat before requesting Offboard and waits for PX4 to confirm `nav_state = 14`. It keeps the starting north and east coordinates and subtracts 2 m from the Down coordinate to command a climb.

| Where to look | What it tells you |
| --- | --- |
| **Observed Flight Phase** | The live panel combines PX4 navigation mode, arming, landed and failsafe status with recent position samples. It can show **Offboard active** before arming. After lift-off it describes motion, such as **Climbing**, **Holding position**, or **Moving in flight**, while PX4 can still be in Offboard. **Landing** reflects PX4 reporting Auto Land (`navState = 18`) while airborne. |
| **Phase Log** | Records changes the browser observes, including recognized transitions to Hold, Offboard, and Auto Land. Its timestamps come from the browser clock. **Export Log** saves the sampled flight telemetry for replay. |
| **3D Flight Path** | The phase badge follows the selected sample and recorded events, such as lift-off and touchdown. On live captures, the subtitle can read `ARMED` during Offboard. A setpoint-based replay labels the pre-landing interval `OFFBOARD` by convention. Use the observed phase and Phase Log for live mode transitions. |
| **2 m Hover Check** | A separate review of the five seconds before Auto Land. It checks altitude within ±20 cm of 2 m and horizontal offset within 35 cm, with enough samples to cover the interval. The 3D badge can show **Hovering** as soon as one sample meets the position limits. |

The selected script owns the mission state machine. The included hover script checks that the X500 is on the ground, disarmed, and ready in Hold, then enters Offboard, arms, and climbs. It requests landing after five continuous seconds within the hover limits while airborne. It confirms landing and disarming, then restores Hold. Selecting a different script changes the mission sequence while the dashboard continues to observe PX4 telemetry and movement.

See [the hover script](flight_hover.py), [the telemetry bridge](system/x500_live.py), and [the dashboard](system/x500_live.html) for the implementation.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The monitor is waiting for PX4 telemetry | Check that Gazebo PX4 SITL and the Micro XRCE-DDS Agent are running and that the ROS 2 workspace is sourced. |
| Preflight is pending or QGroundControl is disconnected | Read the preflight message in QGroundControl and confirm the simulator is landed and disarmed in Hold before starting the exercise. |
| A saved live log opens without a hover result | Enable **2 m Hover Check** and seek past the Auto Land marker. The review needs the position samples from the preceding five seconds. |

## Project files

| Path | Role |
| --- | --- |
| [start_x500_live.cmd](start_x500_live.cmd) | Windows entry point for live mode. |
| [x500_live.sh](system/x500_live.sh) | WSL supervisor for the DDS agent and Python bridge. |
| [x500_live.py](system/x500_live.py) | ROS 2 telemetry bridge and local flight script launcher. |
| [x500_live.html](system/x500_live.html) | Live dashboard and JSON replay viewer. |
| [flight_hover.py](flight_hover.py) | 2 m SITL hover exercise, including preflight and landing checks. |

See [DEVELOPMENT.md](DEVELOPMENT.md) for the decisions and verification behind the current release.
