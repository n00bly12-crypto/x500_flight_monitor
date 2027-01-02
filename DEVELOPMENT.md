# X500 Live development history

English · [한국어](DEVELOPMENT.ko.md)

[v0.1.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.1.0) · [v0.2.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.2.0) · [v0.3.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.3.0) · [v0.4.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.4.0) · [v0.5.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.5.0) · [v0.6.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.6.0) · [v0.7.0](https://github.com/n00bly12-crypto/x500_live/tree/v0.7.0)

[v0.7.0 — Live ArUco recognition](#aruco-07)

X500 Flight Monitor began as a way to check a PX4 X500 hover and grew into a live dashboard for running and reviewing different Python flight scripts. This history combines the original `X500_Live_Final.zip`, the saved project discussion, a reconstructed v0.2.0 build, and the published v0.3.0 source. The original ZIP and intermediate requests establish the order below. The five milestones use the current numbering. The original commits retain their historical labels.

[30 FPS camera performance](#transport-30) · [All 57 flights (CSV)](docs/performance/30fps/history.csv)

## 1. v0.1.0 · The hover exercise and blue dashboard

The first use case was a 2 m hover in PX4 SITL with Gazebo. The Python controller reads fresh ROS 2 telemetry, checks that the vehicle is in Hold, landed and disarmed, and verifies PX4 preflight status. It streams `OffboardControlMode` before requesting Offboard and begins publishing a position `TrajectorySetpoint` once PX4 confirms the mode. The target keeps the initial north and east coordinates and subtracts 2 m from the Down coordinate. After arming, the hover exercise requires five continuous seconds within 20 cm of the target altitude and 35 cm of the horizontal target. The script then requests a SITL landing and checks that PX4 reports landed and disarmed.

The flight-analysis report supplied the reference for three plots covering relative altitude, vertical speed, and horizontal offset. The earlier ZIP contains a Korean-language dashboard with a dark blue palette, a bundled hover replay, and two trajectory views. It puts four large readings with small trend plots in a strip above the maps. The hover check fills a third panel next to the 3D and horizontal views on wide screens. The full time-series plots sit below. This layout presents the readings, flight position, and detailed evidence in three successive bands.

The original build was unversioned. The [v0.1.0 archive](https://github.com/n00bly12-crypto/x500_live/tree/history/v0.1.0) assigns it a retrospective version and uses the original blue stylesheet and Korean interface. The archive starts with an empty recording and can open exported JSON logs. Chrome checks covered the blue layout, replay, and live chart updates with simulated telemetry.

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

### v0.2.0 · Empty startup with an idle drone

The versioned light dashboard opens with an empty recording. The charts show their axes, the readouts show dashes, and the maps show their grids. The little quadcopter remains visible at the origin so the 3D view still has a useful starting state. Its position and heading then follow the selected replay sample or live telemetry.

The [v0.2.0 reconstruction](https://github.com/n00bly12-crypto/x500_live/tree/history/v0.2.0) reverses the later phase-log changes in the saved HTML and bridge. Before renumbering, both reconstructed files matched the recorded sizes of the earlier files. The history branch was created retrospectively.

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

## 5. v0.3.0 · Live flight phases and transition log

The user wanted to see when a new flight phase took over while retaining the ability to change the Python script frequently. The bridge exposed PX4 navigation mode, landed state, and failsafe status. The HTML uses those fields to recognize events such as Offboard, automatic landing, and touchdown. In the air it estimates climb, descent, movement, or position hold from recent positions. Separate entry and exit thresholds help steady the label near the movement boundaries. Stale telemetry and loss of the monitor connection have their own states.

The **Observed Flight Phase** sits under the script controls, beside the existing execution diagnostics. The **Phase Log** timestamps changes as the browser observes them and downloads them as JSON. **Holding position** describes recent vehicle motion. The optional **2 m Hover Check** evaluates the telemetry against the exercise window, while the flight script maintains its own internal five-second timer.

## 6. v0.4.0 · ArUco vision replay

- Added a Vision Replay panel with its own video cursor, ArUco IDs and corners, and a timestamped detection event list. It opens an embedded demo or a matching video and JSON pair.
- Generated a 7.2-second WebM and ran OpenCV ArUco on the encoded video. The result contains 144 frames and records marker loss at 3.55 s and reacquisition at 4.85 s. The source clip and generator are in [vision_demo](https://github.com/n00bly12-crypto/x500_live/tree/v0.4.0/vision_demo).
- Chrome checks covered playback, seeking back across marker loss, missing-result expiry, detection JSON download, and existing flight replay. The local monitor also served the updated HTML and returned live telemetry.

## Earlier verification and GitHub record

- The original ZIP's dashboard matches the earlier unpacked HTML. A saved SITL JSON capture contains position samples and lift-off, land-mode, touchdown, and disarm markers.
- The v0.2.0 reconstruction was opened in Chrome. Startup showed the drone at the origin with an empty recording. Importing a synthetic flight and seeking through it moved the drone with the replay position and heading.
- Chrome tests for v0.3.0 used simulated telemetry to cover Offboard, arming, motion, touchdown, disarming, failsafe, disconnection, recovery, and phase-log download. Python checks verified the bridge's telemetry fields. The entire v0.3.0 sequence still needs a live run with Gazebo and QGroundControl.
- The first publication on GitHub imported v0.3.0, added the project documentation, and enforced the correct checkout line endings for the Windows and WSL launchers. This retrospective records work that happened before those commits.

## v0.5.0

### Screenshots

| X500 Live dashboard | Gazebo simulation |
| --- | --- |
| [![Browser dashboard showing both live cameras, the 3D climb and horizontal drift](docs/screenshots/dashboard-live.png)](docs/screenshots/dashboard-live.png) | [![Gazebo showing the simulated X500 on the marked landing pad beside the runway](docs/screenshots/gazebo-live.png)](docs/screenshots/gazebo-live.png) |
| During the 2 m hover exercise, the dashboard shows 1.88 m and both cameras at 8 FPS. | After landing, the external view shows the same X500 and the H visible in the downward camera. The 3D window is optional. |

### Why we removed ArUco Vision Replay

Flight-script testing focused on PX4 and ROS 2 communication, the flight path and both camera views. We removed the unused ArUco panel to simplify the dashboard and kept **Camera Replay**.

For precision landing, visual servoing and autonomous pickup, we proposed showing marker outlines, IDs and alignment errors directly on the live downward feed.

### Why the clock stalled

The dashboard server was still answering requests while the Gazebo world clock stopped advancing. In this lockstep setup, PX4 waits for simulation time. A stalled renderer can therefore delay position, status and landing messages together. The dashboard then reports stale telemetry. An offset change in a PX4 log alone cannot identify the source of a pause.

We compared Gazebo `/world/default/clock` stamps against monotonic wall time, inspected PX4 ULog timesync and position records, and measured image loads and position changes in Chrome. The live runs used Windows, WSL Ubuntu 22.04, ROS 2 Humble, Gazebo Harmonic, QGroundControl, and the bundled 2 m hover script. Both 480 × 270 cameras targeted 8 Hz each. The first run lost its browser logger after launch and served only as a camera-off comparison.

| Experiment | Observation | Decision |
| --- | --- | --- |
| Hidden PX4 shell with closed input | The interactive prompt repeated until its redirected output reached 148 MB. | Launch the built SITL binary with `-d`. This removed the prompt loop. Camera stalls persisted. |
| OGRE with forced CPU rendering and four workers | Three wall seconds advanced by 0.188, 0.252 and 0.272 simulated seconds. The longest observed position gap was 1,635 ms. The hover script requested landing after stale data. | Investigate the renderer and retain the flight checks. |
| CPU rendering with no worker threads | The world clock froze for over 30 seconds. | Stop the frozen local test and reject this setting. |
| Headless OGRE 2 on CPU | Hover and landing completed, but the world ran at roughly 0.37× real time. | Test host GPU acceleration. |
| OGRE on WSLg with D3D12 | The renderer log identified Intel Iris Xe. The clock advanced near 1× during both hovers. | Remove forced software rendering. Keep the server-only Gazebo configuration and browser display. |

### Two consecutive GPU runs

Both runs used **Stacked** through takeoff, hover and landing. Both exited with code 0, disarmed and restored Hold. The numbers below measure browser update intervals, not end-to-end sensor latency.

| Run | Front / down image loads | Longest position gap | Longest front / down gap |
| --- | --- | --- | --- |
| 1 | 230 / 230 | 68 ms | 225 / 225 ms |
| 2 | 232 / 232 | 87 ms | 226 / 313 ms |

Each observation window lasted about 29 seconds including launch preparation. Both cameras averaged about 8 FPS. These are short hover tests on one PC. Long missions, other GPUs and external vision workloads remain unverified.

### Display and transport changes

- Reuse HTTP connections and request active telemetry on a roughly 40 ms cycle. Retry stalled requests sooner. Fetch the script console less often and limit chart refreshes while retaining position samples for export.
- Cache flight bounds, limit trail drawing, and combine pending canvas redraws. In a separate 14-second synthetic telemetry test with Gazebo cameras, visible position updates rose from 126 to 328. The maximum gap fell from 150 to 67 ms.
- Subscribe to visible feeds on demand. Use Gazebo timestamps to pair the two images, with a 75 ms limit when one arrives late. Keep up to 15 seconds of compressed frames for Camera Replay.
- Trim decorative scenery, skip the vehicle's detailed visuals in onboard cameras and keep physics geometry intact. Keep the generated world in a private overlay and isolate Gazebo traffic by partition.

### Follow-up on main · Dashboard timing and Gazebo shutdown

With 90,000 samples and Flight Data open, the browser spent about 2.3 ms per redraw on average, down from 13.1 ms. The dashboard now caches chart ranges and target changes, examines only the relevant five seconds for hover review, and skips redundant idle redraws. Export still uses the original samples.

Three more runs of `flight_hover.py` completed the 2 m hover, landed, disarmed and returned to Hold. Both feeds averaged 7.9 FPS. The two runs without screenshot capture had maximum browser position gaps of 55 and 56 ms. The screenshot run had a 360 ms gap while Gazebo's clock stayed steady. These short tests do not establish a guaranteed frame rate.

The shutdown crash reproduced in a standalone Gazebo world. A debugger trace placed the failing thread cleanup inside the unloaded WSL library `libd3d12core.so`. The launcher keeps that library resident for Gazebo when available. **Stop X500 Live** lets PX4 exit before Gazebo and avoids repeated signals during renderer cleanup. A separate test of the final button sequence logged `[Gazebo] Server exit status: 0` and confirmed the simulator and monitor processes had exited.

### Checking a new machine

1. Run `start_x500_live.cmd`. Select Stacked and check for **2/2 LIVE**. In WSL, inspect `grep GL_RENDERER ~/.gz/rendering/ogre.log`. The host driver determines which renderer WSLg makes available.
2. In an isolated SITL session choose `flight_hover.py`. Run **Preflight Check**, then **Start SITL Flight**. Watch the live phase and camera rates. To inspect the simulator independently, run `export GZ_PARTITION=x500_live_$(id -u)` followed by `gz topic -e -t /world/default/stats`.
3. If simulation time slows, compare **Flight** with **Stacked** and check for other camera subscribers. If the clock stays steady, inspect DDS freshness and dashboard timing separately. Preserve the stale-data checks.
4. After landing and disarm, export the log and press **Stop X500 Live**. Wait for **Stopped** before closing the tab. Closing a browser tab does not shut down Gazebo, PX4, or the monitor.

## v0.6.0

The current tag uses the [tested 30 FPS camera settings](#transport-30). The history below starts with the original 20 FPS build.

### Reducing browser requests

1. At 8 FPS per camera, the dashboard showed about 24 position changes per second. We replaced the 40 ms telemetry polling loop with server-sent events. If updates stop for 900 ms, polling resumes from the last row and the browser retries streaming after five seconds.
2. We tested 12.5 FPS, then 20 FPS at 480 × 270. At 20 FPS the previous browser fetched about 40 JPEGs per second. Two 2 m hover runs averaged 19.8 and 19.7 FPS per camera, with 48.1 and 46.6 displayed position changes per second. The longest camera gaps were 159 and 201 ms.
3. We kept the 20 FPS target and opened one continuous HTTP response per visible camera. Each JPEG carries its size, frame ID and Gazebo timestamp. The browser handles split frames, skips older frames in a burst and waits up to 40 ms for a matching view. If streaming fails it falls back to individual JPEG requests. Hiding the page or choosing **Flight** releases the video streams.

### Verification

We ran `flight_hover.py` twice with both cameras on in headless Chrome on Windows with WSL2, Gazebo, PX4 SITL and Intel Iris Xe. We counted image load events and observed position changes on browser animation frames. Camera timing includes about 29 seconds per run starting at launch. Position timing covers the active recording. The sample counts compare the browser log with the server after landing.

| Run | Camera requests | Front / down FPS | Longest front / down gap | Position changes/s | Browser / server rows |
| --- | --- | --- | --- | --- | --- |
| 1 | 2 | 19.8 / 19.8 | 150 / 151 ms | 49.0 | 980 / 980 |
| 2 | 2 | 19.8 / 19.8 | 149 / 149 ms | 49.8 | 978 / 978 |

Both flights landed, disarmed and returned to Hold. The longest position gap was 67 ms in each run. Camera gaps over 130 ms occurred during Python startup before arming. Gazebo's clock briefly slowed at launch and ran near real time in flight. Two short hovers on one GPU cannot establish long-mission performance. Separate browser tests covered telemetry fallback, camera loss, layout switching, replay and shutdown.

After landing and disarming, export your log and use **Stop X500 Live**. Wait for **Stopped** before closing the tab.

### Follow-up on main · Camera timing and widescreen controls

We measured image load intervals from the launch click through landing, and sampled Gazebo's clock separately. The published v0.6.0 build had gaps of up to 151 ms before arming. Three idle `gz model --list` probes produced clock gaps of 102–105 ms. A direct scene request in a running process took the clock gap down to 4–6 ms, but starting a separate Gazebo client in the flight script still produced a 145 ms camera gap.

The monitor now opens the Gazebo connection during startup. The launcher and the bundled scripts each request a fresh scene check over that connection. A private socket carries the script's request and response. A missing reply, unexpected world or anything other than one X500 named `x500_0` blocks launch. Keep `sitl_guard.py` with the bundled scripts. Flight setpoints, PX4 mode checks and landing logic are unchanged.

We reduced the camera pairing deadline from 40 to 24 ms and tried 25 FPS. Importing PX4 messages brought the Python process to 16 threads on this PC. The scalar flight examples now default OpenBLAS to one thread if no setting is supplied.

| Test | FPS per camera | 95th percentile gap | Longest camera gap |
| --- | --- | --- | --- |
| v0.6.0 (20 FPS) | 19.8 / 19.8 | 58 / 58 ms | 151 / 149 ms |
| 20 FPS | 20.0 | 58 ms | 90 ms |
| 25 FPS | 24.9 / 25.0 | 47 / 47 ms | 99 / 102 ms |
| 25 FPS + OpenBLAS × 1 | 25.0 / 25.0 | 47 / 46 ms | 63 / 65 ms |

Slashes separate runs. The final two 2 m hovers delivered all 976 and 990 position samples, with 48.5 and 48.2 displayed position changes per second. Both landed, disarmed and returned to Hold. The circle and square scripts passed ground checks only. We started each flight about 11 seconds after opening the dashboard. These figures exclude initial camera startup and do not predict long missions or other GPUs.

At widths of 1100 CSS pixels and above, **Flight Script** sits to the right of the cameras and plots. **Camera Replay** and **Flight Data** expand across the bottom. Narrower windows stack the controls below the cameras.

### Dashboard redraw performance

The 3D path and horizontal track reuse projected trail segments while the view stays unchanged. Seeking backwards, rotating, resizing or changing scale rebuilds the path when needed. The dashboard refreshes folded **Flight Data** controls when opened and draws live charts as they approach the viewport. Recording continues throughout.

With **Flight Data** folded, a headless Chrome benchmark measured the median time spent in the dashboard render function over 70 redraws after 10 warm-up frames.

| Starting samples | Previous | Updated |
| --- | --- | --- |
| 900 | 2.8 ms | 1.2 ms |
| 90,000 | 2.3 ms | 1.0 ms |

Two simulated 2 m hovers on the updated build averaged 25 FPS per camera and 50 displayed position changes per second. All 974 and 980 samples reached the browser. The longest camera intervals were 86 ms with Flight Data open and 96 ms with it folded. The previous dashboard reached 89 ms in the same session. The tests show lower redraw cost, with no demonstrated reduction in peak camera gaps. Flight logic and safety checks are unchanged.

<a id="camera-tests"></a>
<a id="transport-30"></a>

### 30 FPS camera performance

X500 Live v0.6.0 targets **30 FPS per camera** at 480 × 270. The two cameras averaged 29.99 FPS with inline JPEGs. The [original 20 FPS build](https://github.com/n00bly12-crypto/x500_live/tree/3307c72b9f72d9599884b9cd5a794716b4b7bf52) remains available by commit.

![30 FPS camera performance](docs/performance/30fps/history.png)

[All 57 flights (CSV)](docs/performance/30fps/history.csv)

The chart starts with the earliest dual-camera measurements. The CSV covers four later series with individual flight records. Use the series number together with the run ID. Across 57 flights the browser recorded 55,881 position samples.

| Series | Flights | What we learned |
|---|---:|---|
| 01 | 23 | At 25 FPS, grouping Gazebo meshes and notifying each camera independently gave the lowest mean peak across nine configurations (59.4 ms). |
| 02 | 8 | Raising the target to 30 FPS and pacing early pairs reduced the two trial peaks to 65.4 and 68.5 ms. A separate installation check reached 82.7 ms. |
| 03 | 12 | Trail drawing, repaint isolation and revised pairing did not establish a repeatable improvement. The trail variant reached 127.6 ms after restart and was reverted. |
| 04 | 14 | We compared rendering settings, JPEG workers and inline delivery. Only inline delivery reduced the combined peak across all five comparisons. |

The older milestone tests used different observation windows. Compare configurations within a series. The original [detailed counters for series 01](docs/performance/30fps/series-01.csv) include the clock and frame counts.

In five comparisons at a 30 FPS target, inline JPEGs reduced the **mean flight peak from 86.44 to 57.30 ms (34%)**. Each flight peak is the longest browser image load interval on either camera. The highest per-run 95th percentile stayed at 36.5 ms. The main gain was fewer long interruptions.

![Longest gap fell in all five flight pairs](docs\performance\30fps/comparison.png)

[Test report (EN)](docs\performance\30fps/report.md) · [Per-camera timings (CSV)](docs\performance\30fps/timings.csv)

We raised the local camera target from 25 to 30 FPS and paced early frame pairs with up to 12 ms of extra wait. A later trail drawing change lost its advantage after a restart, so we restored the original dashboard before profiling. The following 14 simulated hovers used two 480 × 270 cameras and JPEG quality 84. All 13,696 logged positions reached the browser.

| Initial test, two flights each | Mean FPS | Worst gap (ms) | Decision |
|---|---:|---:|---|
| Original 30 FPS setup | 29.935 | 118.3 | Reference |
| Request two Gazebo anti-aliasing samples instead of four | 29.975 | 84.6 | Keep original image settings |
| Encode JPEGs in separate workers | 30.000 | 82.7 | Remove workers |
| Inline JPEGs in Chrome | 30.005 | 54.3 | Repeat after restart |

In R2, writes around the 118.3 ms pause were at most 42 ms apart. That pointed us downstream of the server. For small JPEGs the browser used a data URL instead of repeatedly creating and revoking Blob URLs. The wire format stayed binary. The replay buffer needs roughly one third more space for the encoded data. Older browsers retain the Blob path.

Across five flights per configuration, mean FPS was 29.966 versus 29.993. The worst gap fell from 118.3 to 76.5 ms. Intervals above 60 ms fell from 13 to 4 counting each view separately. The combined peak improved in every pair, although the front camera alone regressed once from 67.3 to 76.5 ms.

#### What this means for machine learning

**Which learning method does X500 Live use?** The built-in camera pipeline and example flights use no trained model. We optimized the display by repeating the same 2 m hover under different configurations. Developers selected changes by comparing the longest image gap per flight while maintaining 30 FPS. Repeating a flight did not train a policy or update model weights.

| Function | Algorithm in use |
|---|---|
| Front and downward camera synchronization | The [dashboard](system/x500_live.html) pairs frames with identical Gazebo capture timestamps. It sets a 20 ms timeout when only one view has arrived. |
| 30 FPS frame pacing | The next target is 33.3 ms after the previous publication. Early pairs wait up to 12 additional milliseconds. Late pairs publish immediately. Actual timer delays depend on browser load. |
| Hover control | The [example script](flight_hover.py) sends PX4 a position setpoint 2 m above the starting position. Fixed conditions govern the transition from takeoff to hover and landing. |

**Potential learning methods and algorithms for future experiments**

- **Supervised learning.** Label each time window by whether a gap exceeds 60 ms in the following second. Logistic regression could estimate that probability. Linear regression could instead predict the next window’s maximum gap in milliseconds. Use only features available at prediction time.
- **Unsupervised learning.** With enough flight windows, standardize camera callback intervals, JPEG processing times and browser arrival intervals. K-means clustering could reveal recurring delay patterns. Clusters alone cannot establish the cause of a stall.
- **Reinforcement learning.** A separate simulation experiment could let an agent choose how long to wait for frames and learn a policy from rewards that penalize both stutter and display latency. The current timing rules are fixed.
- **Deep learning.** Training a CNN-based detector on landing markers with bounding boxes and class labels would combine deep learning with supervised learning. The former describes the model architecture and the latter describes how labels guide training. The benchmark used no generative image model.

**Evaluation considerations**

- **Choose the right clock.** A 30 FPS camera produces a frame about every 33 ms. A 118 ms display pause spans about 3.5 frame periods. Gazebo frame timestamps in the reference callback trace remained at most 36 ms apart. Counting that pause as three missing training images would mislabel the data. Match images and PX4 poses by synchronized capture time and retain frame IDs.
- **Measure the model's input path.** A detector reading Gazebo directly bypasses the browser change. No model ran here. To test a tracker, replay the same labeled sequences with recorded timing variation and measure capture-to-prediction age, missed detections and ID switches. Use actual elapsed capture time for motion estimates.
- **Check generalization.** Adjacent hover frames are highly correlated. Split training and evaluation by flight and scene. Reserve unseen turns, landings and lighting conditions for evaluation. Repeat with inference active on the target Jetson before attributing any improvement to the perception system.

<a id="aruco-07"></a>

## v0.7.0 — Live ArUco recognition

### Cameras and practice field

The [observer](system/survey.py) reads DICT_4X4_50 markers from both Gazebo feeds before JPEG encoding. It draws the outline, ID and pixel center. Raw JPEGs remain available to independent observers. Camera Replay retains the overlays while the survey stays live.

The [plain field](docs/ArUco_field.svg) has a 4 m grid, four floor markers and two upright targets. Three consecutive sightings on one camera confirm an ID. Repeat visits count once. Downward images provide line offset, heading and crossing cues. Mapping uses Gazebo pose and camera geometry. These observations do not steer the vehicle.

### Dashboard and logs

- The selected filename sits beside Flight Script. Start SITL Flight and Preflight Check share a row. The current phase sits above the survey, with Phase Log closed until requested.
- The compact survey combines the top view, ID count and camera readings. Expand reveals the coordinates. Green labels identify confirmed waypoints and amber shows the live track. Execution Output uses 12 px type. All disclosure headings share typography and arrows.
- Detection history stores the latest 250 sightings, locations and losses. Export JSON before the next arming to keep simulation timestamps and estimated east and north coordinates in metres.

### Routes and verification

The square takes 10 seconds per 4 m side with two-second intermediate stops. The 33-second circle has a 2.83 m radius and a center 2 m north and 2 m east of launch. Both target IDs 1, 3, 2, 4, 1 in sequence. Flight scripts remain at the root and the [shared guard](system/sitl_guard.py) moved into system.

In the earlier ID 7 scene, we repositioned the Gazebo preview model over the four intersections, confirmed all four IDs and saw front ID 7. Returning to ID 1 kept the count at four. The screenshot shows this camera test without PX4 telemetry. End-to-end automated flight and a new FPS benchmark remain unverified.

On the main branch, both routes now target 4 m above takeoff. Use flight_square.py for the grid exercise. The duplicate grid launcher was removed. The separate hover exercise remains at 2 m. We verified all four floor IDs by placing the Gazebo preview model over the intersections at 4 m. This test did not run a PX4 flight.

### v0.7.0 main branch update · 640 × 480 cameras and stacked markers

![Front camera showing ID 6 above ID 5, downward camera showing ID 1, and the shared 5/6 position on the survey map.](docs/screenshots/dashboard-v070-56.png)

**Offline preview** using Gazebo stills. The flight plots and live detection list are idle because this preview has no live PX4 or camera connection.

- The left column stacks the front and downward feeds. The center column stacks 3D Flight Path, Horizontal Track and ArUco survey. Flight Script and Marker Detection share the right column.
- Both cameras use X500 Vision’s estimated 640 × 480 profile with a 65° horizontal field of view. No measured webcam calibration was applied.
- Two west-facing 70 cm markers replace ID 7 at the cell center (E 6 m, N −2 m). ID 5 is centered 2 m above ground and ID 6 at 4 m. A standalone Gazebo test detected both in the same front frame. They share the **5/6** map label because their horizontal coordinates coincide. Only floor IDs 1–4 count toward survey completion.

**Synchronization with [X500 Vision v0.1.0](https://github.com/n00bly12-crypto/x500_vision/blob/main/DEVELOPMENT.md).** The main branch now includes the dashboard, field generator, observer and camera settings shown above. The original v0.7.0 tag is unchanged. Live defines marker geometry. Vision stores physical camera calibration. In a synthetic 3 m test for both camera views, both programs recovered the expected range for IDs 1–6 within 1 mm and skipped ID 7 in field mode. This checks scale consistency only. The earlier 480 × 270 benchmarks do not establish performance at 640 × 480.

### Earlier v0.7.0 screenshots · ID 7 layout

This camera-only Gazebo preview ran without PX4, so the dashboard shows a telemetry warning.

![Dashboard showing ID 7 ahead and ID 1 below](docs/screenshots/dashboard-v070.png)

![Expanded map with four confirmed floor markers and the upright target](docs/screenshots/top-view-v070.png)

![Detection and loss events with simulation times and estimated positions](docs/screenshots/history-v070.png)
