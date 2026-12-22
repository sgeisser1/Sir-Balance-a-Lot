"""Measure achieved frame rate, jitter and dropped frames via SensorTimestamp.

Usage:
    python3 fps.py [width] [height] [target_fps] [n_frames]
"""
import sys

import numpy as np
from picamera2 import Picamera2

width = int(sys.argv[1]) if len(sys.argv) > 1 else 1280
height = int(sys.argv[2]) if len(sys.argv) > 2 else 800
target = float(sys.argv[3]) if len(sys.argv) > 3 else 120.0
n_frames = int(sys.argv[4]) if len(sys.argv) > 4 else 1000

period_us = int(1e6 / target)
picam2 = Picamera2()
config = picam2.create_video_configuration(
    main={"size": (width, height), "format": "YUV420"},
    raw={"size": (width, height), "format": "R8"},   # 8-bit mode: fastest
    controls={"FrameDurationLimits": (period_us, period_us),
              "AeEnable": False, "ExposureTime": min(2000, period_us - 200),
              "AnalogueGain": 4.0},
    buffer_count=6,
)
picam2.configure(config)
picam2.start()

stamps = []
for _ in range(n_frames):
    request = picam2.capture_request()
    stamps.append(request.get_metadata()["SensorTimestamp"])  # ns
    request.release()
picam2.stop()

dt_ms = np.diff(np.array(stamps)) / 1e6
nominal_ms = 1e3 / target
print(f"requested      : {target:.1f} fps ({nominal_ms:.3f} ms)")
print(f"achieved       : {1e3 / dt_ms.mean():.1f} fps")
print(f"dt mean/std    : {dt_ms.mean():.3f} / {dt_ms.std():.3f} ms")
print(f"dt min/max     : {dt_ms.min():.3f} / {dt_ms.max():.3f} ms")
print(f"dropped frames : {(dt_ms > 1.5 * nominal_ms).sum()} of {len(dt_ms)}")
