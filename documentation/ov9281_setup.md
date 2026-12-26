# OV9281 on the Raspberry Pi 5 (`gaffer.local`)

Practical cheat sheet: detect the camera, debug a black picture, measure frame rate and jitter, tune exposure and gain.
All blocks are meant to be copy-pasted into an SSH session (`ssh gaffer@gaffer.local` with username and password `gaffer`).

Scripts for experiments or production can be found in `raspberrypi/` directory.

**Wiring the STROBE pin?** It is not safe to assume 3.3 V: see [section 6, STROBE logic level](#6-strobe-logic-level).

## TL;DR: black picture
**Root cause (verified on gaffer, 2026-12-22):** the sensor, cable and driver are fine. `rpicam-still` in its default mode returns a black image (mean about 0.3) because it switches from the viewfinder mode to a still-capture mode before the shot. On this sensor that switch yields a black frame, even with a fixed exposure and a 5 s timeout. Add **`--immediate`** (or `--zsl`) and the image is normal. `rpicam-vid` and Picamera2 are not affected.

If a picture is black anyway, check in this order:
1. Does it work with `--immediate`? Then you have the issue above.
2. Lens cap, protective film, lens not screwed in, iris ring closed.
3. Scene too dark: try a fixed long exposure and high gain (section 3).
4. Raw frame fine but processed frame black: a pipeline problem (`grab.py` prints both).

The test image also came out upside down, so the camera is mounted inverted. Fix it with `--rotation 180` (rpicam) or `Transform(hflip=1, vflip=1)` (Picamera2).

## 1. Setup and detection

Mode table of this sensor on this Pi:
```bash
rpicam-hello --list-cameras
```
```text
0 : ov9281 [1280x800 10-bit MONO] (/base/axi/pcie@1000120000/rp1/i2c@88000/ov9281@60)
    Modes: 'R8' : 640x400 [309.79 fps - (0, 0)/1280x800 crop]
                  1280x720 [171.79 fps - (0, 0)/1280x720 crop]
                  1280x800 [143.66 fps - (0, 0)/1280x800 crop]
           'R10_CSI2P' : 640x400 [247.83 fps - (0, 0)/1280x800 crop]
                         1280x720 [137.42 fps - (0, 0)/1280x720 crop]
                         1280x800 [114.93 fps - (0, 0)/1280x800 crop]
```
8-bit modes are faster than 10-bit modes at the same resolution (less data per frame). Use 8-bit unless you need the dynamic range.

Kernel messages, the overlay line and the tools:
```bash
grep -n ov9281 /boot/firmware/config.txt          # expect: dtoverlay=ov9281,cam0 (or cam1)
dmesg | grep -i -E "ov9281|rp1-cfe|unicam"        # expect a probe line, no I2C timeouts
sudo apt install -y v4l-utils i2c-tools python3-picamera2 python3-numpy python3-opencv
```
Use the system `python3` for the scripts below, because `picamera2` comes from apt and is not visible inside a venv.

Working directory for the scripts:
```bash
mkdir -p ~/cam && cd ~/cam
```

## 2. Quick command-line tests

Single still with fixed exposure (in microseconds) and gain, no preview window. **Always use `--immediate`**, see the TL;DR:
```bash
rpicam-still --nopreview --immediate --rotation 180 --shutter 10000 --gain 4 -o ~/cam/fixed.png
```
Auto-exposure (`-t` is the time AE gets to settle before the shot; `--immediate` is still required):
```bash
rpicam-still --nopreview --immediate -t 2000 --rotation 180 -o ~/cam/auto.png
```
Raw DNG (unprocessed sensor data, ideal to separate "sensor black" from "pipeline black"):
```bash
rpicam-still --nopreview --immediate --shutter 10000 --gain 4 --raw -o ~/cam/raw.jpg
```
Frame rate benchmark without an encoder (read the fps in the verbose output):
```bash
rpicam-hello --nopreview -t 10000 --mode 1280:800:8 --width 1280 --height 800 --framerate 140 --verbose 2
```
Copy files to the PC (run on the PC, in the repo):
```bash
scp gaffer@gaffer.local:~/cam/*.png /tmp/
```

## 3. Python validation scripts (Picamera2)

### 3.1 `grab.py`: grab a frame and print pixel statistics
Tells you immediately whether the frame is really black (mean near 0) and whether the *raw* sensor data is black as well.
Usage: `python3 grab.py [exposure_us] [gain]`, with no arguments it uses auto-exposure.

```bash
cat > ~/cam/grab.py <<'EOF'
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
EOF
python3 ~/cam/grab.py
python3 ~/cam/grab.py 30000 10
```
Reading the result:
- `main` black **and** `raw` black: no light or sensor not streaming. Check lens, cap, light, cable.
- `raw` has signal, `main` black: processing pipeline problem. Use the raw data directly.
- Mean rises with exposure/gain: the camera works and the scene is just dark.

### 3.2 `controls.py`: list every control with min / max / default
```bash
cat > ~/cam/controls.py <<'EOF'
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
EOF
python3 ~/cam/controls.py
```

### 3.3 `sweep.py`: exposure and gain sweep (find the usable range)
Prints the mean pixel value for each setting. Pick the exposure where the mean is mid-range (about 80 to 180) and nothing is saturated.
```bash
cat > ~/cam/sweep.py <<'EOF'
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
EOF
python3 ~/cam/sweep.py
```

### 3.4 `fps.py`: frame rate and jitter from sensor timestamps
This is the measurement that matters for control: the *regularity* of frames, not only the mean fps.
Usage: `python3 fps.py [width] [height] [fps] [n_frames]`, for example `python3 fps.py 640 400 200 2000`.
```bash
cat > ~/cam/fps.py <<'EOF'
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
EOF
python3 ~/cam/fps.py 1280 800 140 1000
python3 ~/cam/fps.py 640 400 300 2000
```
Raise the target fps until `achieved` falls behind `requested` or `dropped frames` appears. That is the practical limit of this setup. Compare it with the sensor-mode limits in section 1.

### 3.5 `live.py`: live view as MJPEG over HTTP (no monitor on the Pi)
Open `http://gaffer.local:8000` in the PC browser to aim and focus the lens (the lens is manual-focus).
```bash
cat > ~/cam/live.py <<'EOF'
"""Stream the camera as MJPEG on port 8000 for focusing and aiming."""
import io
import socketserver
import threading
from http import server

from picamera2 import Picamera2
from picamera2.encoders import MJPEGEncoder
from picamera2.outputs import FileOutput


class StreamingOutput(io.BufferedIOBase):
    def __init__(self) -> None:
        self.frame = None
        self.condition = threading.Condition()

    def write(self, buf: bytes) -> int:
        with self.condition:
            self.frame = buf
            self.condition.notify_all()
        return len(buf)


class Handler(server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
        self.end_headers()
        try:
            while True:
                with output.condition:
                    output.condition.wait()
                    frame = output.frame
                self.wfile.write(b"--FRAME\r\nContent-Type: image/jpeg\r\n"
                                 b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n")
                self.wfile.write(frame + b"\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass


class Server(socketserver.ThreadingMixIn, server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


picam2 = Picamera2()
picam2.configure(picam2.create_video_configuration(
    main={"size": (1280, 800)},
    controls={"FrameDurationLimits": (33333, 33333)}))   # 30 fps is plenty for viewing
output = StreamingOutput()
picam2.start_recording(MJPEGEncoder(), FileOutput(output))
try:
    Server(("", 8000), Handler).serve_forever()
finally:
    picam2.stop_recording()
EOF
python3 ~/cam/live.py        # stop with Ctrl+C
```

## 4. Troubleshooting

| Symptom | Likely cause | Check or fix |
|---|---|---|
| Picture completely black | `rpicam-still` without `--immediate` (verified); otherwise lens cap, closed iris, too dark | Add `--immediate`, or run `grab.py 30000 10` |
| Picture upside down | Camera mounted inverted | `--rotation 180` / `Transform(hflip=1, vflip=1)` |
| `raw` has signal, `main` black | Processing pipeline | Work with the raw stream, or fix exposure and gain manually |
| `no cameras available` | Cable, port or overlay | `dmesg`, check `cam0`/`cam1` in `config.txt`, reseat the cable |
| fps below the mode limit | Exposure longer than the frame time, or 10-bit mode | Shorten the exposure, use the `R8` mode, set `FrameDurationLimits` |
| Controls seem ignored | Applied with a delay of a few frames | Wait 3 to 5 frames after `set_controls` |
| `ModuleNotFoundError: picamera2` | Running inside a venv | Use the system `python3` |
| Blurry picture | Manual focus ring | Use `live.py` and turn the lens slowly |

## 5. Next steps
- Pick the final mode: `640x400` in `R8` gives the highest rate (up to 309 fps), `1280x800` gives full field of view (up to 143 fps).
- Save the chosen exposure, gain and frame duration in a YAML file (as with the other parameters of this project) once they are settled.
- Log the jitter numbers from `fps.py`, because they feed the latency model for sim-to-real.

## 6. STROBE logic level

**Result:** STROBE is most likely **1.8 V logic**, so it needs a level shifter before it reaches the STM32.

### 6.1 Experiment
**Question:** what is the high level of STROBE, and can it drive an STM32 input pin directly?

**Setup:** HIOKI DT4256 multimeter between STROBE and GND, camera streaming. Sanity check of the meter: GND to 3V3 reads 3.29 V.

```bash
rpicam-hello -t 0 --framerate 100 --shutter 32000 --gain 1
```

The terminal reported `100.01 fps` and `exp 9753.00`: a frame at 100 fps lasts only 10 ms, so the requested 32 ms exposure was capped.

| Measurement | Value |
|---|---|
| DC voltage | 0.8 V |
| AC voltage (true RMS) | 0.98 V |
| Signal frequency | 100 Hz |

### 6.2 Math
A DC reading of a pulsing signal is its **average**, not its high level, so one reading is not enough.

Model STROBE as a rectangular pulse train with period $T = 1/f$ that is at $V_{high}$ for a time $t_w$ and at 0 V otherwise. The duty cycle is $D = t_w / T = t_w f$.

The DC reading is the mean over one period:

$$V_{DC} = \frac{1}{T}\int_0^T v(t)\,dt = D\,V_{high}$$

The total RMS value is:

$$V_{RMS} = \sqrt{\frac{1}{T}\int_0^T v(t)^2\,dt} = \sqrt{D}\,V_{high}$$

The AC range removes the mean and reports the RMS of what remains:

$$V_{AC}^2 = V_{RMS}^2 - V_{DC}^2 = D\,(1-D)\,V_{high}^2$$

This gives two equations for the two unknowns $V_{high}$ and $D$. Adding the squares removes the $D^2$ term:

$$V_{DC}^2 + V_{AC}^2 = D\,V_{high}^2 = V_{DC}\,V_{high}$$

Therefore:

$$V_{high} = \frac{V_{DC}^2 + V_{AC}^2}{V_{DC}}, \qquad D = \frac{V_{DC}}{V_{high}}, \qquad t_w = \frac{D}{f}$$

With the measured values:

$$V_{high} = \frac{0.8^2 + 0.98^2}{0.8} \approx 2.0\ \text{V}, \qquad D \approx 0.40, \qquad t_w \approx 4.0\ \text{ms}$$

**Cross-check against the two standard logic levels** (predicted AC reading for the measured 0.8 V DC):

| Assumed $V_{high}$ | $D = V_{DC}/V_{high}$ | Predicted $V_{AC}$ | Measured |
|---|---|---|---|
| 1.8 V | 0.44 | 0.89 V | 0.98 V |
| 3.3 V | 0.24 | 1.41 V | 0.98 V |

**Limits of the method:** it assumes clean edges, a low level of exactly 0 V, and a pulse shape within the meter's AC bandwidth. No error bars were calculated, so treat 2.0 V as an estimate that separates 1.8 V from 3.3 V, not as a precise level.

### 6.3 Conclusion
- **Level:** the data fits 1.8 V much better than 3.3 V.
- **STM32:** at a 3.3 V supply, the input is only guaranteed to read "high" above about $0.7 \times V_{DD} = 2.3$ V (check the STM32F446 datasheet). Even the 2.0 V estimate is below that.
- **Action:** put a one-way level shifter between STROBE and the STM32, for example an SN74LV1T34 powered from 3.3 V, and connect the grounds.

### 6.4 Open: what does the pulse width mean?
If STROBE were high for the whole exposure, $D$ would be $9.753\ \text{ms} \times 100\ \text{Hz} \approx 0.975$, and the DC reading at 1.8 V about 1.76 V. The measurement says $D \approx 0.40$.

Earlier DC-only readings do not give a consistent width either (0.8 V at 137 fps, 0.5 V at 30 fps with `--shutter 32000`).

So **do not yet assume that the two STROBE edges mark the start and end of the exposure.** Before using STROBE for timestamps, record it with a logic analyser (or STM32 input capture, after the level shifter) at several exposures and frame rates, and find out how the width behaves and which edge is tied to the exposure.
