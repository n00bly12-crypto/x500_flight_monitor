# X500 Live v0.13.0 · Vision Replay

Open X500_Monitor.html or start the monitor with Start_X500_Live.cmd. Expand **Vision
Replay** and select **Load ArUco Demo**. Press **Play** or drag the Vision
slider. Select a time in the event list to jump to a detection transition.

The synthetic clip shows ArUco ID 7 entering view, tilting, disappearing, and
returning. OpenCV processed the encoded WebM to produce the accompanying
timestamped detections. Each frame includes its marker IDs and corners, or
an empty result when the camera sees no marker.

For a custom clip, choose **Open Video** and then **Open Detections**. The
JSON must use the x500-vision/1 format and match the video dimensions.
Vision Replay uses the video's media time. The main slider still shows flight
time, so the synthetic video can be tested independently.

The browser demo is self-contained. The video and JSON are also in this
folder for inspection and reuse. Run the generator in Ubuntu with OpenCV
ArUco and VP8/WebM support to regenerate the two files.

    python3 vision_demo/make_aruco_demo.py

Analyze an existing clip with a selected dictionary.

    python3 vision_demo/make_aruco_demo.py --input recording.webm --dictionary 4X4_50
