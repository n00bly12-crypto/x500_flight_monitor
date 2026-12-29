# X500 Live v0.14.0

English · [한국어](README.ko.md)

Fly a simulated PX4 X500 from Windows. The browser shows live front and downward Gazebo cameras beside the 3D flight path and horizontal track.

> [!IMPORTANT]
> **Use Stop X500 Live in the upper right before closing the dashboard.**
> Closing the tab leaves the simulation running. For a normal shutdown, wait for landing and disarm, export any logs you want, press **Stop X500 Live** once and wait for **Stopped**. A new session can otherwise reconnect to an old world or find its ports occupied.

## Run live

Use an isolated simulator with no real flight controller connected. The Windows launcher expects WSL Ubuntu-22.04, ROS 2 Humble, Gazebo Harmonic, PX4 in `~/PX4-Autopilot`, matching PX4 messages in `~/px4_ros2_ws`, MicroXRCEAgent, Python gz.transport13, gz.msgs10, OpenCV and NumPy. Install QGroundControl as `~/QGroundControl-x86_64.AppImage` for automatic startup. Use [check_version.cmd](check_version.cmd) to inspect the environment.

Clone the release in PowerShell. GitHub source ZIPs omit the runnable files.

    git clone --branch v0.14.0 https://github.com/n00bly12-crypto/x500_live.git
    cd x500_live
    .\start_x500_live.cmd

Wait for live telemetry and **2/2 LIVE**. Choose [flight_hover.py](flight_hover.py), run **Preflight Check**, then use **Start SITL Flight** when ready. The hover exercise targets 2 m and requests landing. [Circle](flight_circle.py) and [square](flight_square.py) exercises are also included.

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

Two consecutive 2 m hover tests with both cameras reached roughly 8 FPS per feed on Intel Iris Xe. The longest dashboard position gaps were 68 ms and 87 ms. [Read the optimization tests and limitations](DEVELOPMENT.md#v0140).

If both cameras stall, try **Flight** and check `grep GL_RENDERER ~/.gz/rendering/ogre.log` in Ubuntu. The tested GPU path reported D3D12. For manual Gazebo tools, first run `export GZ_PARTITION=x500_live_$(id -u)`. Rebuild with `make px4_sitl` inside PX4-Autopilot after changing PX4 source.

## Replay a sample flight

1. Download [x500_live.html](x500_live.html) and the [synthetic 2 m hover log](docs/examples/synthetic-2m-hover.json). Use GitHub’s **Download raw file** button on each file page.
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

See [the hover script](flight_hover.py), [the telemetry bridge](x500_live.py), and [the dashboard](x500_live.html) for the implementation.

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
| [x500_live.sh](x500_live.sh) | WSL supervisor for the DDS agent and Python bridge. |
| [x500_live.py](x500_live.py) | ROS 2 telemetry bridge and local flight script launcher. |
| [x500_live.html](x500_live.html) | Live dashboard and JSON replay viewer. |
| [flight_hover.py](flight_hover.py) | 2 m SITL hover exercise, including preflight and landing checks. |

See [DEVELOPMENT.md](DEVELOPMENT.md) for the decisions and verification behind the current release.
