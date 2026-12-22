"""Live tuning UI and frame-timing monitor for the OV9281 on the Raspberry Pi 5.

The camera captures at the setpoint frame rate. The browser receives at most
the stream rate (15 fps by default). Every 10 s the frame timing of the last
window is published to the page and printed to the terminal. Timing uses the
sensor timestamps, so Python and network delays do not distort the numbers.

Usage:
    python3 live_ui.py                    # port 8000, setpoint 15 fps
    python3 live_ui.py --port 8080 --fps 60 --stream-fps 15
"""
import argparse
import json
import threading
import time
from http import server
from typing import Any

import cv2
import numpy as np
from libcamera import Transform
from picamera2 import Picamera2

RESOLUTIONS: dict[str, tuple[int, int]] = {
    "640x400": (640, 400),
    "1280x720": (1280, 720),
    "1280x800": (1280, 800),
}
# Maximum frame rate of the 8-bit sensor mode per resolution (rpicam-hello --list-cameras).
MAX_FPS: dict[str, float] = {"640x400": 309.79, "1280x720": 171.79, "1280x800": 143.66}
TYPES: dict[str, type] = {
    "ae": bool, "exposure_us": int, "gain": float,
    "resolution": str, "fps": float, "stream": bool,
}
STATS_SIZE: tuple[int, int] = (320, 200)  # size of the statistics stream
READBACK_KEYS = ("ExposureTime", "AnalogueGain", "DigitalGain", "FrameDuration")
REPORT_PERIOD_S = 10.0   # publish timing statistics this often
MISSED_FACTOR = 1.5      # an interval longer than this many periods counts as missed

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OV9281 live tuning</title>
<style>
  body { font-family: sans-serif; margin: 16px; background: #111; color: #eee;
         display: flex; gap: 24px; flex-wrap: wrap; align-items: flex-start; }
  #view { width: 960px; max-width: 100%; aspect-ratio: 16 / 10; background: #000;
          border: 1px solid #333; display: flex; align-items: center; justify-content: center; }
  #live { width: 100%; height: 100%; object-fit: contain; display: none; }
  #offmsg { color: #777; font-size: 18px; display: none; }
  .panel { flex: 1; min-width: 520px; }
  h3 { margin: 18px 0 6px; font-size: 13px; color: #999; text-transform: uppercase; letter-spacing: 0.06em; }
  .box { font-family: monospace; background: #1c1c1c; border: 1px solid #333; padding: 8px; white-space: pre; margin: 0; }
  table { border-collapse: collapse; width: 100%; table-layout: fixed; }
  td { padding: 8px 6px; vertical-align: middle; border-bottom: 1px solid #222; }
  td.name { width: 130px; color: #ccc; }
  .slider { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .slider input[type=range] { flex: 1; min-width: 0; }
  .num { font-family: monospace; width: 230px; flex: none; white-space: nowrap; font-size: 15px; }
  select, input[type=number] { background: #222; color: #eee; border: 1px solid #444; padding: 3px; }
  input[type=number] { width: 80px; }
  .note { font-size: 12px; color: #888; margin-top: 4px; }
  .badge { display: inline-block; font-size: 12px; padding: 3px 7px; border-radius: 3px; }
  .in-use { background: #22482a; color: #cfe9d3; }
  .pending { background: #7a5200; color: #ffe2a8; }
  .ignored { background: #3a3a3a; color: #aaa; }
  .buttons { margin-top: 14px; display: flex; gap: 10px; align-items: center; }
  button { padding: 7px 16px; background: #2a5a9a; color: #fff; border: 0; border-radius: 3px; cursor: pointer; font-size: 14px; }
  button:disabled { background: #2a2a2a; color: #666; cursor: default; }
  #dirty { color: #ffe2a8; font-size: 13px; }
  #status { font-size: 13px; min-height: 18px; margin-top: 8px; color: #bbb; }
</style>
</head>
<body>
<div id="view">
  <img id="live" alt="live preview">
  <div id="offmsg">stream disabled (camera still running)</div>
</div>
<div class="panel">
  <h3>In use now</h3>
  <pre class="box" id="inuse">connecting...</pre>

  <h3>Settings: change, then Apply</h3>
  <table>
    <colgroup><col style="width: 130px"><col><col style="width: 260px"></colgroup>
    <tr>
      <td class="name">Auto exposure</td>
      <td><input type="checkbox" id="ae"></td>
      <td><span class="badge" id="ae_badge"></span></td>
    </tr>
    <tr>
      <td class="name">Exposure</td>
      <td><div class="slider"><input type="range" id="exp" min="0" max="1000" step="1">
          <span class="num" id="exp_val"></span></div></td>
      <td><span class="badge" id="exp_badge"></span></td>
    </tr>
    <tr>
      <td class="name">Analogue gain</td>
      <td><div class="slider"><input type="range" id="gain" step="0.1">
          <span class="num" id="gain_val"></span></div></td>
      <td><span class="badge" id="gain_badge"></span></td>
    </tr>
    <tr>
      <td class="name">Resolution</td>
      <td><select id="res"><option>640x400</option><option>1280x720</option><option>1280x800</option></select></td>
      <td><span class="badge" id="res_badge"></span></td>
    </tr>
    <tr>
      <td class="name">Camera frame rate</td>
      <td><input type="number" id="fps" min="1" max="300" step="any"> fps
          <div class="note" id="fps_note"></div></td>
      <td><span class="badge" id="fps_badge"></span></td>
    </tr>
    <tr>
      <td class="name">Stream to browser</td>
      <td><input type="checkbox" id="stream"> <span class="note" id="stream_note"></span></td>
      <td><span class="badge" id="stream_badge"></span></td>
    </tr>
  </table>
  <div class="buttons">
    <button id="apply" disabled>Apply</button>
    <button id="revert" disabled>Revert</button>
    <span id="dirty"></span>
  </div>
  <div id="status"></div>

  <h3>Camera timing (published every 10 s)</h3>
  <pre class="box" id="timing">waiting for the first window...</pre>

  <h3>Image statistics (in use)</h3>
  <pre class="box" id="stats"></pre>
</div>
<script>
const $ = (id) => document.getElementById(id);
let limits = null;   // ranges and limits reported by the server
let inUse = null;    // settings the camera is using
let applied = {};    // values the camera reports for the last frame
let pending = null;  // what the form currently holds

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const expFromSlider = (v) => Math.round(limits.exposure_us[0] *
  Math.pow(limits.exposure_us[1] / limits.exposure_us[0], v / 1000));
const sliderFromExp = (e) => clamp(Math.round(1000 * Math.log(e / limits.exposure_us[0]) /
  Math.log(limits.exposure_us[1] / limits.exposure_us[0])), 0, 1000);
const fmt = (x, d = 1) => (x === undefined || x === null ? "-" : Number(x).toFixed(d));

function setBadge(id, kind, text) {
  const el = $(id);
  el.className = "badge " + kind;
  el.textContent = text;
}

function writeForm() {
  $("ae").checked = pending.ae;
  $("exp").value = sliderFromExp(pending.exposure_us);
  $("gain").value = pending.gain;
  $("res").value = pending.resolution;
  $("fps").value = pending.fps;
  $("stream").checked = pending.stream;
}

// Recompute the numbers next to the controls, the badges and the Apply state.
function refresh() {
  const p = pending, u = inUse;
  $("exp_val").textContent = `${p.exposure_us} µs (${(p.exposure_us / 1000).toFixed(2)} ms)`;
  $("gain_val").textContent = Number(p.gain).toFixed(1);

  const aeChanged = p.ae !== u.ae;
  setBadge("ae_badge", aeChanged ? "pending" : "in-use",
           aeChanged ? `pending (in use: ${u.ae ? "on" : "off"})` : "in use");

  if (p.ae) {
    setBadge("exp_badge", "ignored", "not used: auto exposure on");
    setBadge("gain_badge", "ignored", "not used: auto exposure on");
  } else {
    const expChanged = u.ae || p.exposure_us !== u.exposure_us;
    setBadge("exp_badge", expChanged ? "pending" : "in-use",
             expChanged ? `pending (in use: ${u.ae ? "auto" : u.exposure_us + " µs"})` : "in use");
    const gainChanged = u.ae || p.gain !== u.gain;
    setBadge("gain_badge", gainChanged ? "pending" : "in-use",
             gainChanged ? `pending (in use: ${u.ae ? "auto" : u.gain.toFixed(1)})` : "in use");
  }

  const resChanged = p.resolution !== u.resolution;
  setBadge("res_badge", resChanged ? "pending" : "in-use",
           resChanged ? `pending (in use: ${u.resolution})` : "in use");

  const fpsChanged = Number(p.fps) !== u.fps;
  setBadge("fps_badge", fpsChanged ? "pending" : "in-use",
           fpsChanged ? `pending (in use: ${u.fps} fps)` : "in use");
  const cap = limits.max_fps[p.resolution];
  const over = Number(p.fps) > cap;
  $("fps_note").textContent = over
    ? `above the sensor maximum of ${cap} fps at ${p.resolution}: the camera cannot reach this`
    : `sensor maximum at ${p.resolution}: ${cap} fps`;
  $("fps_note").style.color = over ? "#ff8a8a" : "#888";

  const streamChanged = p.stream !== u.stream;
  setBadge("stream_badge", streamChanged ? "pending" : "in-use",
           streamChanged ? `pending (in use: ${u.stream ? "on" : "off"})` : "in use");
  $("stream_note").textContent = `${limits.stream_fps} fps`;

  const dirty = aeChanged || resChanged || fpsChanged || streamChanged ||
    p.exposure_us !== u.exposure_us || p.gain !== u.gain;
  $("apply").disabled = !dirty;
  $("revert").disabled = !dirty;
  $("dirty").textContent = dirty ? "unapplied changes" : "all settings applied";
}

// Show the settings in use and what the camera reports back.
function renderInUse() {
  const u = inUse, a = applied;
  const exposure = u.ae ? `AUTO   (camera chose ${fmt(a.ExposureTime, 0)} µs)`
    : `${u.exposure_us} µs   (camera reports ${fmt(a.ExposureTime, 0)} µs)`;
  const gain = u.ae ? `AUTO   (camera chose ${fmt(a.AnalogueGain, 2)})`
    : `${Number(u.gain).toFixed(1)}   (camera reports ${fmt(a.AnalogueGain, 2)})`;
  const stream = u.stream ? `on, ${limits.stream_fps} fps` : "off";
  $("inuse").textContent =
    `auto exposure: ${u.ae ? "ON" : "OFF"}\\n` +
    `exposure     : ${exposure}\\n` +
    `gain         : ${gain}\\n` +
    `resolution   : ${u.resolution}\\n` +
    `camera fps   : ${u.fps} setpoint  (frame duration ${fmt(a.FrameDuration, 0)} µs)\\n` +
    `stream       : ${stream}`;
}

function renderReport(r) {
  if (!r || r.published === undefined) return;
  const lines = [
    `published   : ${r.published}  (window ${r.window_s} s)`,
    `setpoint    : ${fmt(r.setpoint_fps)} fps   stream ${r.stream_on ? "on" : "off"}`,
    `frames      : ${r.frames}`,
  ];
  if (r.fps !== undefined) {
    lines.push(`achieved    : ${fmt(r.fps, 2)} fps`);
    lines.push(`interval    : mean ${fmt(r.interval_mean_ms, 3)} ms   std ${fmt(r.interval_std_ms, 3)} ms`);
    lines.push(`            : min ${fmt(r.interval_min_ms, 3)} ms   max ${fmt(r.interval_max_ms, 3)} ms`);
    lines.push(`missed      : ${r.missed}  (gaps over 1.5 periods)`);
  } else {
    lines.push("not enough frames for statistics");
  }
  lines.push(`process CPU : ${fmt(r.cpu_pct, 0)} %`);
  $("timing").textContent = lines.join("\\n");
}

function renderStats(st) {
  $("stats").textContent =
    `mean luma       : ${fmt(st.mean)} / 255\\n` +
    `saturated >=250 : ${fmt(st.saturated_pct)} %\\n` +
    `dark <=5        : ${fmt(st.dark_pct)} %`;
}

// The live image is only requested while the stream is in use.
function showStream(on) {
  const img = $("live");
  if (on && !img.getAttribute("src")) img.setAttribute("src", "/stream.mjpg");
  if (!on && img.getAttribute("src")) img.removeAttribute("src");
  img.style.display = on ? "block" : "none";
  $("offmsg").style.display = on ? "none" : "block";
}

function applyState(s) {
  limits = s.limits;
  inUse = s.settings;
  applied = s.applied;
  showStream(inUse.stream);
  renderInUse();
  renderStats(s.stats);
  renderReport(s.report);
}

function setStatus(text, ok) {
  $("status").textContent = text;
  $("status").style.color = ok ? "#9dd9a0" : "#ff8a8a";
}

async function poll() {
  applyState(await (await fetch("/state")).json());
  refresh();
}

async function apply() {
  const body = {ae: pending.ae, exposure_us: pending.exposure_us, gain: pending.gain,
                resolution: pending.resolution, fps: pending.fps, stream: pending.stream};
  const r = await fetch("/set", {method: "POST",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const data = await r.json();
  if (!r.ok) {
    setStatus("Not applied: " + data.error, false);
    refresh();
    return;
  }
  applyState(data);
  pending = {...inUse};
  writeForm();
  refresh();
  setStatus("Applied at " + new Date().toLocaleTimeString(), true);
}

function revert() {
  pending = {...inUse};
  writeForm();
  refresh();
  setStatus("Reverted to the settings in use", true);
}

$("ae").onchange = () => { pending.ae = $("ae").checked; refresh(); };
$("exp").oninput = () => { pending.exposure_us = expFromSlider(+$("exp").value); refresh(); };
$("gain").oninput = () => { pending.gain = +$("gain").value; refresh(); };
$("res").onchange = () => { pending.resolution = $("res").value; refresh(); };
$("fps").oninput = () => { pending.fps = +$("fps").value; refresh(); };
$("stream").onchange = () => { pending.stream = $("stream").checked; refresh(); };
$("apply").onclick = apply;
$("revert").onclick = revert;

async function init() {
  const s = await (await fetch("/state")).json();
  applyState(s);
  pending = {...inUse};
  $("gain").min = limits.gain[0];
  $("gain").max = Math.min(limits.gain[1], 16);
  writeForm();
  refresh();
  setInterval(poll, 500);
}
init();
</script>
</body>
</html>
"""


def format_report(report: dict[str, Any]) -> str:
    """Format a timing report as one terminal line.

    Args:
        report: Report produced by CameraTuner._publish_report.

    Returns:
        A single line of text.
    """
    if "fps" not in report:
        return (f"[{report['published']}] {report['frames']} frames in "
                f"{report['window_s']} s, not enough for statistics")
    return (f"[{report['published']}] setpoint {report['setpoint_fps']:.1f} fps, "
            f"achieved {report['fps']:.2f} fps, interval "
            f"{report['interval_mean_ms']:.3f} +/- {report['interval_std_ms']:.3f} ms "
            f"(min {report['interval_min_ms']:.3f}, max {report['interval_max_ms']:.3f}), "
            f"missed {report['missed']}, cpu {report['cpu_pct']:.0f} %, "
            f"stream {'on' if report['stream_on'] else 'off'}")


class CameraTuner:
    """Owns the camera and the capture thread. All camera calls run in that thread."""

    def __init__(self, fps: float, stream_fps: float) -> None:
        """Start the camera with default settings.

        Args:
            fps: Initial camera frame rate setpoint in frames per second.
            stream_fps: Maximum frame rate sent to the browser.
        """
        self.stream_fps = stream_fps
        self.stream_period = 1.0 / stream_fps
        self.settings: dict[str, Any] = {
            "ae": False,
            "exposure_us": 8000,
            "gain": 4.0,
            "resolution": "1280x800",
            "fps": fps,
            "stream": True,
        }
        self.cond = threading.Condition()    # guards jpeg, metadata, stats, report
        self.jpeg = b""
        self.jpeg_seq = 0
        self.metadata: dict[str, Any] = {}
        self.stats: dict[str, float] = {}
        self.report: dict[str, Any] = {}
        self.update_lock = threading.Lock()  # one settings change at a time
        self.command_lock = threading.Lock() # guards self.command
        self.command: dict[str, Any] | None = None
        self.picam2 = Picamera2()
        self._start()
        ex_lo, ex_hi, _ = self.picam2.camera_controls["ExposureTime"]
        g_lo, g_hi, _ = self.picam2.camera_controls["AnalogueGain"]
        self.limits = {"exposure_us": (ex_lo, ex_hi), "gain": (g_lo, g_hi)}
        self._reset_window()
        self.running = True
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()

    def _start(self) -> None:
        """Configure the camera for the current resolution, start it and apply controls."""
        width, height = RESOLUTIONS[self.settings["resolution"]]
        config = self.picam2.create_video_configuration(
            main={"size": (width, height), "format": "RGB888"},
            lores={"size": STATS_SIZE, "format": "YUV420"},
            transform=Transform(hflip=1, vflip=1),
            buffer_count=4,
        )
        self.picam2.configure(config)
        self.picam2.start()
        self.picam2.set_controls(self._controls())

    def _controls(self) -> dict[str, Any]:
        """Build the libcamera controls from the current settings.

        Returns:
            Controls for set_controls. Exposure and gain are only included
            when auto exposure is off.
        """
        period_us = int(1e6 / self.settings["fps"])
        controls: dict[str, Any] = {
            "AeEnable": self.settings["ae"],
            "FrameDurationLimits": (period_us, period_us),
        }
        if not self.settings["ae"]:
            controls["ExposureTime"] = min(int(self.settings["exposure_us"]), period_us)
            controls["AnalogueGain"] = float(self.settings["gain"])
        return controls

    def _reset_window(self) -> None:
        """Start a new timing window. Only called from the capture thread."""
        self.window_ts: list[int] = []
        self.window_t0 = time.monotonic()
        self.window_cpu0 = time.process_time()

    def _run_command(self) -> None:
        """Apply a pending settings change. Only called from the capture thread."""
        with self.command_lock:
            command = self.command
            self.command = None
        if command is None:
            return
        old = self.settings
        try:
            new = {**old, **command["changes"]}
            if new["resolution"] != old["resolution"]:
                self.picam2.stop()
                self.settings = new
                self._start()
            else:
                self.settings = new
                self.picam2.set_controls(self._controls())
            self._reset_window()
        except Exception as err:
            self.settings = old
            command["error"] = str(err)
        finally:
            command["done"].set()

    def _capture_loop(self) -> None:
        """Capture frames at the setpoint until stopped."""
        last_sent = -1e9
        while self.running:
            try:
                self._run_command()
                request = self.picam2.capture_request()
                try:
                    metadata = request.get_metadata()
                    lores = request.make_array("lores").copy()
                    now = time.monotonic()
                    send = self.settings["stream"] and now - last_sent >= 0.9 * self.stream_period
                    frame = request.make_array("main").copy() if send else None
                finally:
                    request.release()
            except Exception as err:  # keep the thread alive and report the problem
                print(f"capture error: {err}", flush=True)
                time.sleep(0.5)
                continue

            if "SensorTimestamp" in metadata:
                self.window_ts.append(int(metadata["SensorTimestamp"]))
            luma = lores[: STATS_SIZE[1]]  # Y plane of the YUV420 stream
            stats = {
                "mean": float(luma.mean()),
                "saturated_pct": float((luma >= 250).mean() * 100),
                "dark_pct": float((luma <= 5).mean() * 100),
            }
            with self.cond:
                self.metadata = {k: metadata[k] for k in READBACK_KEYS if k in metadata}
                self.stats = stats
            if frame is not None:
                last_sent = now
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ok:
                    with self.cond:
                        self.jpeg = buf.tobytes()
                        self.jpeg_seq += 1
                        self.cond.notify_all()
            if time.monotonic() - self.window_t0 >= REPORT_PERIOD_S:
                self._publish_report()

    def _publish_report(self) -> None:
        """Summarise the frame timing of the current window and publish it."""
        elapsed = time.monotonic() - self.window_t0
        report: dict[str, Any] = {
            "published": time.strftime("%H:%M:%S"),
            "window_s": round(elapsed, 1),
            "setpoint_fps": self.settings["fps"],
            "stream_on": self.settings["stream"],
            "frames": len(self.window_ts),
            "cpu_pct": 100 * (time.process_time() - self.window_cpu0) / elapsed,
        }
        if len(self.window_ts) >= 3:
            dt_ms = np.diff(np.array(self.window_ts, dtype=np.int64)) / 1e6
            nominal_ms = 1e3 / self.settings["fps"]
            report.update({
                "fps": float(1e3 / dt_ms.mean()),
                "interval_mean_ms": float(dt_ms.mean()),
                "interval_std_ms": float(dt_ms.std()),
                "interval_min_ms": float(dt_ms.min()),
                "interval_max_ms": float(dt_ms.max()),
                "missed": int((dt_ms > MISSED_FACTOR * nominal_ms).sum()),
            })
        with self.cond:
            self.report = report
        print(format_report(report), flush=True)
        self._reset_window()

    def update(self, changes: dict[str, Any]) -> None:
        """Apply new settings. Returns once the capture thread has applied them.

        Args:
            changes: Subset of the settings: ae, exposure_us, gain,
                resolution, fps, stream.

        Raises:
            ValueError: If a key is unknown or a value is out of range.
            RuntimeError: If the camera fails to apply the change.
        """
        if not isinstance(changes, dict):
            raise ValueError("body must be a JSON object")
        unknown = set(changes) - set(TYPES)
        if unknown:
            raise ValueError(f"unknown settings: {sorted(unknown)}")
        clean = {k: TYPES[k](v) for k, v in changes.items()}
        if "resolution" in clean and clean["resolution"] not in RESOLUTIONS:
            raise ValueError(f"resolution must be one of {list(RESOLUTIONS)}")
        if "fps" in clean and not 1 <= clean["fps"] <= 300:
            raise ValueError("fps must be between 1 and 300")
        if "exposure_us" in clean and clean["exposure_us"] < 1:
            raise ValueError("exposure_us must be positive")
        with self.update_lock:
            command: dict[str, Any] = {"changes": clean, "done": threading.Event(), "error": None}
            with self.command_lock:
                self.command = command
            if not command["done"].wait(timeout=15):
                raise RuntimeError("the camera thread did not respond within 15 s")
            if command["error"]:
                raise RuntimeError(f"camera error: {command['error']}")

    def state(self) -> dict[str, Any]:
        """Return settings in use, camera readback, statistics and limits.

        Returns:
            A JSON-serialisable dictionary for the web page.
        """
        period_us = 1e6 / self.settings["fps"]
        ex_lo, ex_hi = self.limits["exposure_us"]
        g_lo, g_hi = self.limits["gain"]
        with self.cond:
            return {
                "settings": dict(self.settings),
                "applied": dict(self.metadata),
                "stats": dict(self.stats),
                "report": dict(self.report),
                "limits": {
                    "exposure_us": [float(max(ex_lo, 50)), float(min(ex_hi, period_us))],
                    "gain": [float(g_lo), float(g_hi)],
                    "max_fps": MAX_FPS,
                    "stream_fps": self.stream_fps,
                },
            }

    def close(self) -> None:
        """Stop the capture thread and the camera."""
        self.running = False
        self.thread.join(timeout=5)
        self.picam2.stop()


class Handler(server.BaseHTTPRequestHandler):
    """Serves the page, the MJPEG stream, the JSON state and settings updates."""

    tuner: CameraTuner  # set in main() before serving

    def do_GET(self) -> None:
        """Route GET requests."""
        if self.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.encode())
        elif self.path == "/state":
            self._send(200, "application/json", json.dumps(self.tuner.state()).encode())
        elif self.path == "/stream.mjpg":
            self._stream()
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        """Apply settings sent as a JSON object to /set."""
        if self.path != "/set":
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            self.tuner.update(json.loads(body or b"{}"))
        except (ValueError, TypeError) as err:
            self._send(400, "application/json", json.dumps({"error": str(err)}).encode())
            return
        except RuntimeError as err:
            self._send(500, "application/json", json.dumps({"error": str(err)}).encode())
            return
        self._send(200, "application/json", json.dumps(self.tuner.state()).encode())

    def _send(self, code: int, ctype: str, body: bytes) -> None:
        """Send a complete response.

        Args:
            code: HTTP status code.
            ctype: Content-Type header value.
            body: Response body.
        """
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _stream(self) -> None:
        """Send new frames as a multipart MJPEG stream until the client disconnects."""
        tuner = self.tuner
        if not tuner.settings["stream"]:
            self._send(503, "application/json", b'{"error": "stream disabled"}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        last_seq = -1
        try:
            while tuner.settings["stream"]:
                with tuner.cond:
                    tuner.cond.wait_for(
                        lambda: tuner.jpeg_seq != last_seq or not tuner.settings["stream"],
                        timeout=2.0)
                    seq, jpeg = tuner.jpeg_seq, tuner.jpeg
                if seq == last_seq or not jpeg:
                    continue
                last_seq = seq
                self.wfile.write(
                    b"--FRAME\r\nContent-Type: image/jpeg\r\n"
                    + f"Content-Length: {len(jpeg)}\r\n\r\n".encode()
                    + jpeg
                    + b"\r\n"
                )
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format: str, *args: Any) -> None:
        """Silence the per-request log lines."""


def main() -> None:
    """Parse arguments, start the camera and serve the tuning page until Ctrl+C."""
    parser = argparse.ArgumentParser(description="Live tuning UI for the OV9281.")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default 8000)")
    parser.add_argument("--fps", type=float, default=15.0,
                        help="initial camera frame rate setpoint (default 15)")
    parser.add_argument("--stream-fps", type=float, default=15.0,
                        help="maximum frame rate sent to the browser (default 15)")
    args = parser.parse_args()

    tuner = CameraTuner(fps=args.fps, stream_fps=args.stream_fps)
    Handler.tuner = tuner
    httpd = server.ThreadingHTTPServer(("", args.port), Handler)
    print(f"Open http://gaffer.local:{args.port} in a browser on the same network. Ctrl+C to stop.",
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        tuner.close()


if __name__ == "__main__":
    main()
