"""Grab one frame from the OV9281, print pixel statistics and save a PNG.

Usage:
    python3 grab.py                 # auto exposure
    python3 grab.py 20000 8         # exposure 20 ms, analogue gain 8
"""
import sys
import time

import cv2
import numpy as np
from picamera2 import Picamera2


def stats(name: str, img: np.ndarray) -> None:
    """Print min/mean/max of an image.

    Args:
        name: Label printed in front of the statistics.
        img: Image array.
    """
    print(f"{name:10s} dtype={img.dtype} shape={img.shape} "
          f"min={img.min()} mean={img.mean():.2f} max={img.max()}")


def main() -> None:
    picam2 = Picamera2()
    config = picam2.create_still_configuration(
        main={"size": (1280, 800), "format": "RGB888"},
        raw={"size": (1280, 800)},
    )
    picam2.configure(config)

    if len(sys.argv) == 3:
        picam2.set_controls({"AeEnable": False,
                             "ExposureTime": int(sys.argv[1]),
                             "AnalogueGain": float(sys.argv[2])})
    picam2.start()
    time.sleep(2.0)  # let auto exposure settle / controls apply

    request = picam2.capture_request()
    main_img = request.make_array("main")
    raw_img = request.make_array("raw")
    meta = request.get_metadata()
    request.release()
    picam2.stop()

    stats("main", main_img)
    stats("raw", raw_img.view(np.uint8) if raw_img.dtype != np.uint8 else raw_img)
    print("ExposureTime [us]:", meta.get("ExposureTime"),
          "| AnalogueGain:", meta.get("AnalogueGain"),
          "| DigitalGain:", meta.get("DigitalGain"))

    cv2.imwrite("grab.png", main_img[:, :, 0])
    print("saved grab.png")


if __name__ == "__main__":
    main()
