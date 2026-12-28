# X500 Live Flight Monitor

English · [한국어](README.ko.md)

X500 Live is a Windows launcher and browser dashboard for a PX4 X500 software-in-the-loop simulation. The Python bridge connects ROS 2 telemetry to the dashboard. The monitor displays the 3D trajectory, horizontal track, relative altitude, vertical speed, horizontal offset, and time airborne.

## Run live

1. Set up WSL Ubuntu 22.04 with ROS 2 Humble, the PX4 ROS message workspace at `~/px4_ros2_ws`, PX4-Autopilot with Gazebo, and Micro XRCE-DDS Agent. The launcher can open QGroundControl if its AppImage is installed in the Ubuntu home folder.
2. Keep the launcher, HTML, Python bridge, and shell supervisor together. Run `Start_X500_Live.cmd`.
3. Choose a trusted Python flight script in the monitor. The included `x500_hover.py` exposes separate **Preflight Check** and **Start SITL Flight** buttons. Use the launcher with a simulator isolated from real flight controllers.
4. Open **Phase Log** to review and download the observed transitions. Use **Export Log** to save the sampled flight data for replay.

Open `X500_Monitor.html` directly to replay an exported JSON log. Live telemetry and script launch require the local bridge.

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

See [DEVELOPMENT.md](DEVELOPMENT.md) for the decisions and verification behind the current release.
