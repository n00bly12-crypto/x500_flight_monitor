# X500 Live Flight Monitor v0.2.1

X500 Live is a Windows launcher and browser dashboard for a PX4 X500 software-in-the-loop simulation. The Python bridge connects ROS 2 telemetry to the dashboard. The monitor displays the 3D trajectory, horizontal track, relative altitude, vertical speed, horizontal offset, and time airborne.

## Run live

1. Set up WSL Ubuntu 22.04 with ROS 2 Humble, the PX4 ROS message workspace at `~/px4_ros2_ws`, PX4-Autopilot with Gazebo, and Micro XRCE-DDS Agent. The launcher can open QGroundControl if its AppImage is installed in the Ubuntu home folder.
2. Keep the launcher, HTML, Python bridge, and shell supervisor together. Run `Start_X500_Live.cmd`.
3. Choose a trusted Python flight script in the monitor. The included `x500_hover.py` exposes separate **Preflight Check** and **Start SITL Flight** buttons. Use the launcher with a simulator isolated from real flight controllers.
4. Open **Phase Log** to review and download the observed transitions. Use **Export Log** to save the sampled flight data for replay.

Open `X500_Monitor.html` directly to replay an exported JSON log. Live telemetry and script launch require the local bridge.

See [DEVELOPMENT.md](DEVELOPMENT.md) for the decisions and verification behind the current release.
