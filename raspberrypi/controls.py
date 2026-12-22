"""Print all camera controls (min, max, default) and the sensor modes."""
from picamera2 import Picamera2

picam2 = Picamera2()
print("--- controls (min, max, default) ---")
for name, (lo, hi, default) in picam2.camera_controls.items():
    print(f"{name:28s} min={lo}  max={hi}  default={default}")
print("--- sensor modes ---")
for mode in picam2.sensor_modes:
    print(f"{mode['size']}  {mode['format']}  {mode['bit_depth']} bit  "
          f"max {mode['fps']:.1f} fps  exposure {mode['exposure_limits']} us")
