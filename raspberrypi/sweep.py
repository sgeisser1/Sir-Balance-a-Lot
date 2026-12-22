"""Sweep exposure time and gain, print mean brightness for each setting."""
import time

from picamera2 import Picamera2

EXPOSURES_US = [100, 300, 1000, 3000, 8000, 20000]
GAINS = [1.0, 4.0, 16.0]

picam2 = Picamera2()
picam2.configure(picam2.create_video_configuration(
    main={"size": (1280, 800), "format": "RGB888"}))
picam2.start()

print("exposure_us  gain   mean   max")
for gain in GAINS:
    for exp in EXPOSURES_US:
        picam2.set_controls({"AeEnable": False, "ExposureTime": exp,
                             "AnalogueGain": gain,
                             "FrameDurationLimits": (max(exp, 8000), max(exp, 8000))})
        time.sleep(0.5)               # controls take a few frames to apply
        picam2.capture_array("main")  # discard one stale frame
        img = picam2.capture_array("main")[:, :, 0]
        print(f"{exp:11d}  {gain:4.1f}  {img.mean():6.1f}  {img.max():4d}")
picam2.stop()
