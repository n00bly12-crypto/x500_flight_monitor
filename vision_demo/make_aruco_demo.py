#!/usr/bin/env python3
"""Create the X500 replay clip and detect the ArUco markers in the encoded video."""
import argparse
import json
import math
from pathlib import Path

import cv2 as cv
import numpy as np

WIDTH, HEIGHT, FPS = 640, 360, 20
DEMO_FRAMES = 144
MARKER_ID = 7
DICTIONARY = "4X4_50"


def marker_dictionary(family):
    return cv.aruco.getPredefinedDictionary(getattr(cv.aruco, "DICT_" + family))


def demo_frame(t, tile, background):
    frame = background.copy()
    if .65 <= t < 3.55 or 4.85 <= t:
        progress = min(1, max(0, (t-.65)/1.4))
        tilt = min(1, max(0, (t-2.02)/1.18))
        x = -125 + 437 * progress
        if t >= 4.85:
            x = 410 - 76 * min(1, (t-4.85)/1.7)
            tilt = .46 + .38 * min(1, (t-4.85)/1.7)
        y = 182 + 12 * math.sin(t * 1.6)
        target = np.array([[-94+39*tilt,-77-12*tilt], [94-21*tilt,-77+27*tilt],
                           [94-4*tilt,89-21*tilt], [-94+24*tilt,89+13*tilt]], dtype=np.float32)
        target += (x, y)
        side = tile.shape[0]-1
        source = np.float32([[0,0],[side,0],[side,side],[0,side]])
        transform = cv.getPerspectiveTransform(source, target)
        cv.warpPerspective(tile, transform, (WIDTH, HEIGHT), dst=frame,
                           flags=cv.INTER_NEAREST, borderMode=cv.BORDER_TRANSPARENT)
    cv.putText(frame, "X500 / SYNTHETIC ARUCO TEST", (18,32),
               cv.FONT_HERSHEY_SIMPLEX, .58, (52,61,62), 1, cv.LINE_AA)
    return frame


def write_demo(path):
    dictionary = marker_dictionary(DICTIONARY)
    marker = cv.aruco.generateImageMarker(dictionary, MARKER_ID, 160)
    tile = cv.cvtColor(cv.copyMakeBorder(marker, 32,32,32,32, cv.BORDER_CONSTANT, value=248),
                       cv.COLOR_GRAY2BGR)
    background = np.full((HEIGHT, WIDTH, 3), (219,224,224), dtype=np.uint8)
    for x in range(0, WIDTH, 40):
        cv.line(background, (x,0), (x,HEIGHT-1), (206,213,214), 1)
    for y in range(0, HEIGHT, 40):
        cv.line(background, (0,y), (WIDTH-1,y), (206,213,214), 1)
    writer = cv.VideoWriter(str(path), cv.VideoWriter_fourcc(*"VP80"), FPS, (WIDTH,HEIGHT))
    if not writer.isOpened():
        raise RuntimeError("OpenCV needs a video backend with VP8/WebM encoding.")
    try:
        for i in range(DEMO_FRAMES):
            writer.write(demo_frame(i/FPS, tile, background))
    finally:
        writer.release()


def detect(video, family):
    camera = cv.VideoCapture(str(video))
    if not camera.isOpened():
        raise RuntimeError(f"Could not read {video}.")
    detector = cv.aruco.ArucoDetector(marker_dictionary(family))
    fps = camera.get(cv.CAP_PROP_FPS)
    width = int(camera.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(camera.get(cv.CAP_PROP_FRAME_HEIGHT))
    if not math.isfinite(fps) or fps <= 0 or min(width, height) <= 0:
        camera.release()
        raise RuntimeError("The clip must provide its frame rate and dimensions.")
    frames = []
    try:
        while True:
            ok, pixels = camera.read()
            if not ok:
                break
            # Prefer decoder presentation time. Some backends only supply frame indices.
            t = camera.get(cv.CAP_PROP_POS_MSEC)/1000
            if not math.isfinite(t) or t < 0 or (frames and t <= frames[-1]["t"]):
                t = len(frames)/fps
            if frames and t <= frames[-1]["t"]:
                raise RuntimeError("The decoder returned non-monotonic timestamps.")
            corners, ids, _ = detector.detectMarkers(cv.cvtColor(pixels, cv.COLOR_BGR2GRAY))
            markers = [dict(id=int(number), corners=points.reshape(4,2).round(3).tolist())
                       for points, number in zip(corners, ids.flatten())] if ids is not None else []
            frames.append(dict(t=round(t, 6), markers=sorted(markers, key=lambda marker: marker["id"])))
    finally:
        camera.release()
    if not frames:
        raise RuntimeError("The clip contains no readable frames.")
    return dict(schema="x500-vision/1", video=dict(width=width, height=height, fps=fps),
                detector=dict(name="OpenCV ArUco", dictionary="DICT_"+family, version=cv.__version__),
                frames=frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Analyze an existing clip instead of generating a demo")
    parser.add_argument("--dictionary", default=DICTIONARY, help="OpenCV ArUco dictionary name without DICT_")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    video = args.input or args.output_dir / "aruco_demo.webm"
    if args.input is None:
        if args.dictionary != DICTIONARY:
            parser.error(f"The generated demo uses {DICTIONARY}. Use --input for a different dictionary.")
        write_demo(video)
    result = detect(video, args.dictionary)
    target = args.output_dir / (video.stem + ".json")
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    identified = sum(bool(frame["markers"]) for frame in result["frames"])
    print(f"{target.name}: {len(result['frames'])} frames, {identified} with a marker")


if __name__ == "__main__":
    main()
