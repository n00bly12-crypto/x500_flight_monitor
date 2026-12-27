# Development log

The early milestones below were reconstructed from the project discussion. The first source snapshot imported into Git is the downloadable v0.12.0 bundle.

## Live telemetry and script selection

- The display grew from a hover exercise into a live dashboard for different Python flight scripts. The file picker detects the SITL and preflight options exposed by the selected script. Scripts with different options can use their defaults or the advanced arguments field.
- The Windows launcher starts or reuses the Ubuntu and ROS 2 environment, Gazebo X500 SITL, and the local telemetry bridge. The monitor reports delayed or missing PX4 telemetry, failed preflight checks, and QGroundControl connection loss.
- The trajectory views sit between the script controls and the three measurement charts. Relative altitude, vertical speed, horizontal offset, and airborne time appear alongside the charts. Flight data can be exported as JSON and opened for replay.

## v0.11.1 · Dashboard presentation

- Moved to a white layout with English labels and D2Coding typography. The header shows the software version.
- Removed the sample-log label, bundled trajectory, and PDF export from the dashboard. The 3D drone remains visible at the origin on startup and follows the position and heading as telemetry arrives or a log is replayed.
- Chrome checks covered the empty startup, drone position, replay heading, and altitude rendering.

## v0.12.0 · Observed flight phases

- Added an observed phase indicator and timestamped phase log with JSON download. The HTML infers phase transitions from PX4 status and recent motion, so the selected Python script does not have to emit phase messages.
- The Python bridge exposes the PX4 navigation mode, landed state, and failsafe flag. The dashboard distinguishes mode transitions from motion such as climb, descent, and holding position.
- **Holding position** describes movement observed in recent telemetry. A controller's internal hover timer and tolerance checks are private to that script.
- Chrome tests with simulated packets covered Offboard, arming, climb, position hold, descent, landing, touchdown, disarming, telemetry loss, reconnection, and phase-log download. The Python bridge snapshot and ZIP contents were also checked. The phase monitor still needs a complete Gazebo and QGroundControl retest with the live PX4 stack.

## Measurement reference

Horizontal offset is the straight-line distance in the north-east plane from the last valid ground position before arming. Relative altitude is the vertical distance from that position's elevation. Both are PX4 estimates. Relative altitude approximates height above the ground where the terrain stays level with the start.
