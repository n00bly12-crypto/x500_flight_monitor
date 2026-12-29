# x500_live development history

X500 Flight Monitor began as a way to check a PX4 X500 hover and grew into a live dashboard for running and reviewing different Python flight scripts. This history combines the original `X500_Live_Final.zip`, the saved project discussion, a reconstructed v0.11.1 build, and the published v0.12.0 source. The original ZIP and intermediate requests establish the order below. Version numbers are recorded where they appeared in the application.

## 1. v0.10.0 · The hover exercise and blue dashboard

The first use case was a 2 m hover in PX4 SITL with Gazebo. The Python controller reads fresh ROS 2 telemetry, checks that the vehicle is in Hold, landed and disarmed, and verifies PX4 preflight status. It streams `OffboardControlMode` before requesting Offboard and begins publishing a position `TrajectorySetpoint` once PX4 confirms the mode. The target keeps the initial north and east coordinates and subtracts 2 m from the Down coordinate. After arming, the hover exercise requires five continuous seconds within 20 cm of the target altitude and 35 cm of the horizontal target. The script then requests a SITL landing and checks that PX4 reports landed and disarmed.

The flight-analysis report supplied the reference for three plots covering relative altitude, vertical speed, and horizontal offset. The earlier ZIP contains a Korean-language dashboard with a dark blue palette, a bundled hover replay, and two trajectory views. It puts four large readings with small trend plots in a strip above the maps. The hover check fills a third panel next to the 3D and horizontal views on wide screens. The full time-series plots sit below. This layout presents the readings, flight position, and detailed evidence in three successive bands.

The original build was unversioned. The [v0.10.0 archive](https://github.com/n00bly12-crypto/x500_live/tree/history/v0.10.0) assigns it a retrospective version and uses the original blue stylesheet and Korean interface. The archive starts with an empty recording and can open exported JSON logs. Chrome checks covered the blue layout, replay, and live chart updates with simulated telemetry.

## 2. From one flight to a live monitor

The user wanted to run scripts other than `x500_hover.py` and watch the three plots update while a flight was underway. The **Flight Script** section added a Python file picker, a launch button, and expandable execution output. The monitor can start a script using its defaults, detect the packaged script's `--fly-sitl` and `--check` options, or pass arguments entered under **Advanced Arguments**. The two common actions became separate **Start SITL Flight** and **Preflight Check** buttons so the command-line option could be chosen from the browser.

Live operation depends on four parts working together. `Start_X500_Live.cmd` starts or reuses the Windows-to-WSL environment and checks the ROS 2 setup. `start_x500_live.sh` supervises the local bridge and coordinates the DDS agent. `x500_display.py` reads ROS 2 messages and serves the HTML and telemetry. The browser refreshes the readings, plots, and trajectory from that stream. QGroundControl provides the PX4 connection and preflight diagnostics used during setup.

The Windows launcher was revised after reports that the CMD, PX4, ROS 2, and HTML were becoming disconnected. The browser gained specific notices for missing or delayed telemetry, QGroundControl connection loss, and pending preflight checks. The launcher can reuse a compatible monitor, and browser polling can reconnect after a bridge interruption. The project was distributed as a downloadable ZIP with the launcher, supervisor, bridge, HTML, and hover script kept together.

```mermaid
flowchart LR
    CMD["Windows launcher"] --> WSL["WSL · ROS 2 · DDS agent"]
    PX4["Gazebo X500 · PX4 SITL"] <-->|"ROS 2 messages"| WSL
    WSL --> Bridge["Python monitor bridge"]
    Bridge -->|"Telemetry JSON"| HTML["HTML flight monitor"]
    HTML -->|"Selected Python script"| Bridge
    Bridge --> Runner["Local script process"]
    Runner -->|"Offboard control"| WSL
```

## 3. Reorganizing and simplifying the UI

The next layout revision brought each large reading beside the graph that explains it. Relative altitude, vertical speed, and horizontal offset each got a chart row. Airborne time moved into the shared flight-data header. The user placed the **3D Flight Path** and **Horizontal Track** directly below the code selector and above the time-series plots. This puts the launch controls at the point of action, the maps where the result first becomes visible, and the numerical details below them.

The visual redesign translated the interface to English and adopted a white background, thin rules, neutral buttons, and locally installed D2Coding with a monospace fallback. The requested design reference was Guido van Rossum's plain personal homepage. The monitor uses native HTML controls, CSS Grid for the two trajectory panes and metric rows, and flex layouts for control groups. At 680 px and below, the panes stack and each chart moves below its reading. Less frequently used details, such as script arguments, execution output, and the hover review, live in expandable sections. [Design reference](https://gvanrossum.github.io/)

A PDF-style trajectory export was explored during the redesign. The final simplification removed the PDF export, the sample-log caption, and the fixed date and recording name from the header. The version badge shows the application version. **Export Log** saves telemetry as JSON for later replay, and **Download HTML** saves the monitor itself.

### v0.11.1 · Empty startup with an idle drone

The versioned light dashboard opens with an empty recording. The charts show their axes, the readouts show dashes, and the maps show their grids. The little quadcopter remains visible at the origin so the 3D view still has a useful starting state. Its position and heading then follow the selected replay sample or live telemetry.

The [v0.11.1 reconstruction](https://github.com/n00bly12-crypto/x500_live/tree/history/v0.11.1) reverses the later phase-log changes in the saved HTML and bridge. Both reconstructed files match the recorded sizes of the earlier files. The history branch was created retrospectively.

## 4. How the dashboard is drawn

| UI area | What it shows | How it is implemented |
| --- | --- | --- |
| Header and flight controls | Version, Live/Replay, JSON import/export, HTML download, script selection | HTML buttons and file inputs. The header reads the version from an HTML meta tag. Execution output sits under the script controls. |
| 3D Flight Path | North/east ground grid, height scale, path, current position, drone heading | Canvas 2D projects north, east, and altitude onto a tilted view. Dragging rotates the view. The drone is drawn from a fuselage, four arms and rotors, landing skids, and a nose marker. The sketch uses the recorded heading. |
| Horizontal Track | Top-down motion around the origin, with north up | A second Canvas 2D view draws the same position samples on an east/north grid. The scale expands to fit larger horizontal movements. |
| Flight Data | Three graphs, their current values and units, and airborne time | A shared Canvas plotting function draws each series with its own vertical scale and the same time scale. The altitude graph can show PX4's setpoint, and the plots mark lift-off, land mode, touchdown, and disarm. |
| Replay controls | Play/pause, speed, time scrubber, and a pinned reference flight | All views share one cursor. Clicking a chart or moving the scrubber selects a sample by timestamp. Replay advances the cursor with animation frames. Live mode follows the newest sample until the user scrubs or pauses the view. |

The bridge uses PX4's last valid position on the ground before arming as the live origin. Each row carries time since arming, north and east displacement in centimetres, relative altitude in metres, vertical speed in m/s, and heading in radians. A live row can also contain a target altitude. For display, relative altitude is `start_down - current_down` and vertical speed is `-vz`, so upward motion reads positive. Horizontal offset is `sqrt(north² + east²)`, the straight-line distance across the ground plane. Height above the local surface is approximated by relative altitude where the ground is level with the start.

The browser reads new rows in batches and redraws from the same recording for Live and Replay. Each canvas is scaled for the display's pixel density. Long trails are sampled for drawing while the retained samples remain available for export. These choices keep the maps, numeric readouts, and plots synchronized while playback or live telemetry moves the cursor.

## 5. v0.12.0 · Live flight phases and transition log

The user wanted to see when a new flight phase took over while retaining the ability to change the Python script frequently. The bridge exposed PX4 navigation mode, landed state, and failsafe status. The HTML uses those fields to recognize events such as Offboard, automatic landing, and touchdown. In the air it estimates climb, descent, movement, or position hold from recent positions. Separate entry and exit thresholds help steady the label near the movement boundaries. Stale telemetry and loss of the monitor connection have their own states.

The **Observed Flight Phase** sits under the script controls, beside the existing execution diagnostics. The **Phase Log** timestamps changes as the browser observes them and downloads them as JSON. **Holding position** describes recent vehicle motion. The optional **2 m Hover Check** evaluates the telemetry against the exercise window, while the flight script maintains its own internal five-second timer.

## 6. v0.13.0 · ArUco vision replay

- Added a Vision Replay panel with its own video cursor, ArUco IDs and corners, and a timestamped detection event list. It opens an embedded demo or a matching video and JSON pair.
- Generated a 7.2-second WebM and ran OpenCV ArUco on the encoded video. The result contains 144 frames and records marker loss at 3.55 s and reacquisition at 4.85 s. The source clip and generator are in [vision_demo](vision_demo).
- Chrome checks covered playback, seeking back across marker loss, missing-result expiry, detection JSON download, and existing flight replay. The local monitor also served the updated HTML and returned live telemetry.

## Verification and GitHub record

- The original ZIP's dashboard matches the earlier unpacked HTML. A saved SITL JSON capture contains position samples and lift-off, land-mode, touchdown, and disarm markers.
- The v0.11.1 reconstruction was opened in Chrome. Startup showed the drone at the origin with an empty recording. Importing a synthetic flight and seeking through it moved the drone with the replay position and heading.
- Chrome tests for v0.12.0 used simulated telemetry to cover Offboard, arming, motion, touchdown, disarming, failsafe, disconnection, recovery, and phase-log download. Python checks verified the bridge's telemetry fields. The entire v0.12.0 sequence still needs a live run with Gazebo and QGroundControl.
- The first publication on GitHub imported v0.12.0, added the project documentation, and enforced the correct checkout line endings for the Windows and WSL launchers. This retrospective records work that happened before those commits.
