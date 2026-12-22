# Hardware Research
Research, AI-generated content and decisions on the hardware: [warnings](#0-implementation-warnings), [what we build](#1-what-we-are-building), [options per subsystem](#2-subsystems-options-and-choices) with the [wiring](#24-wiring), [key specs per component](#3-key-specs-per-component), [minimum motor specs](#4-minimum-motor-specs) and [bench checks](#5-bench-checks).

# 0. Implementation warnings
- **Voltage limit:** set 6–12 V in software and raise it slowly. Never exceed 20 V, the motor's rating, or the windings may overheat; above 12 V only in short bursts ([section 4](#4-minimum-motor-specs)).
- **Motor resistance:** measure it between two motor wires on arrival. Listings say 38.2 Ω or 11.1 Ω, and it sets current, torque and heat.
- **Shield pads before power-up:** set the logic voltage pad to **3.3 V** (the wrong setting can damage the Nucleo or ESP32) and solder the enable pad (D8). See the [v4 pad guide](https://docs.simplefoc.com/pads_soldering_v4).
- **Shield regulator off:** its 8 V linear regulator would turn the excess of 24 V into heat. Power the Nucleo over USB.
- **Encoder pins:** D11–D13 are SPI and chip-select is D4, fixed by the shield's SPI connector ([wiring](#24-wiring)).
- **Current-sense code:** shields v3 and v4 use different amplifiers, so v3 tutorials need changed settings.
- **Debugging:** a breakpoint stops the control loop. Disable the driver before stepping through motor code.
- **Watchdog:** zero the torque if Pi commands stop for about 50 ms, and keep a torque limit in firmware.
- **Rod tip:** it moves at several m/s. Use a guard or a clear zone, and an emergency stop.
- **USB:** flash the microcontroller from native Windows; WSL2 needs extra setup to see USB devices.
- **Camera cable:** connect or disconnect the camera ribbon only with the Pi powered off.
- **Trigger pin:** check the camera module's FSIN voltage level before wiring it to a microcontroller pin.

# 1. What we are building
A motor turns a disk in a vertical plane, and a rod hangs from a free bearing near the rim. Turning the disk swings the rod up and balances it, like a cart-pole with a rotating base. The action is the disk torque ([dynamics](../documentation/dynamics.md)). The disk angle comes from the motor's encoder and the rod angle from a camera, so nothing rides on the disk and it can spin freely.

There are three subsystems: the **drive train** (motor, encoder, driver board, microcontroller, power supply), the **mechanics** (disk, rod, bearing, frame) and **vision and Raspberry Pi**.

```
MIPI camera ──► Raspberry Pi: marker detection → Kalman filter → policy
                  │ USB serial: torque ↓      ↑ disk angle with timestamp, about 1 kHz
                Microcontroller: FOC loop ◄── encoder (SPI)
                  │ PWM signals
                Driver board ◄── 24 V supply
                  │ 3 phase wires
                Motor

PC (outside the real-time loop): training, logging, plots
```

The Raspberry Pi runs the whole real-time loop: it sees the rod, estimates the state and computes the torque. That leaves no PC or Wi-Fi hop in the loop, and Linux timing is steadier than Windows. The PC only trains the policy and logs data.

**Policy on the Pi:**
- Train on the PC with PyTorch. The Pi only needs the trained weights, so export them (NumPy arrays or an ONNX file) instead of installing PyTorch.
- A small network is a few matrix multiplications; time it against the camera's frame period.
- Export the observation normalisation and the action scaling and clipping together with the weights.
- Check the port: feed recorded observations to both PyTorch and the Pi code. The actions must agree.
- If the loop is too slow, try ONNX Runtime or a Pi 5.

**Constraints:** 300–500 USD, cheap first prototype preferred; AliExpress where possible; 3D-printed parts printed or ordered.

**Open questions:**
- Continuous rotation, or ±1 turn? ±1 turn allows a tethered rod encoder for ground truth.
- Swing-up in the first prototype, or balance only? Swing-up needs more torque margin.
- Own 3D printer, or ordered parts only?
- Which Raspberry Pi model (4 or 5)?
- Does the camera module expose the FSIN trigger pin, and does triggering work on the Pi?

# 2. Subsystems: options and choices
## 2.1 Drive train
The action is a torque, so the actuator should deliver commanded torque directly and add little that the simulation doesn't model.

| Actuator | Torque control | Main flaw | Verdict |
|---|---|---|---|
| Direct-drive brushless motor (BLDC) with field-oriented control (FOC) | Yes: current is proportional to torque | Cogging | **Recommended** |
| Stepper, step/direction driver | No: commands motion | Action becomes velocity; sim and policy change | Cheapest fallback |
| Stepper with FOC | Yes | Strong detent; needs a finer encoder | Possible |
| Brushed DC with gearbox | Yes | Backlash and friction | Avoid |
| Hobby servo | No | Hidden control loop | Avoid |

A [sim-to-real study](https://arxiv.org/pdf/2105.12189) names gearbox backlash and stiction as the main simulation gap on its cart-pole. FOC switches the three motor phases based on the rotor angle, so current maps cleanly to torque.

**Motor:** a gimbal motor, a slow, high-resistance BLDC. Candidate: **iFlight GM4108H-120T with AS5048A encoder** (0.12–0.18 Nm listed, 11 pole pairs, hollow shaft). The smaller 2804 lists about 0.03 Nm, below the holding torque in [section 4](#4-minimum-motor-specs). Specs: [3.1](#31-motor).

**Encoder:** the fitted AS5048A (absolute, 14-bit, SPI). Buying it fitted saves aligning a magnet. Specs: [3.2](#32-disk-encoder).

**Control electronics:** a microcontroller runs the motor loop with steady timing, which a general-purpose computer cannot guarantee, and a driver board turns its signals into motor current. The firmware is [SimpleFOC](https://docs.simplefoc.com/foc_current_torque_mode): open, with many cheap boards. [ODrive closed its firmware at 0.6.0](https://hackaday.io/project/202366-the-unnamed-spider-bot/log/239789-steadywin-gim6010-8-stock-controller-vs-odrive-vs-tinymovr), and [moteus](https://hackaday.com/2022/07/04/moteus-open-source-bldc-controller-gets-major-upgrade) costs more.

| Option | Boards | Current sensing | Step-through debugging | Verdict |
|---|---|---|---|---|
| Nucleo-F446RE + SimpleFOCShield v4.1 | 2, stacked | Inline | Yes | **Chosen** |
| ESP32-S3 + Shield v4.1 | 2, jumper wires | Inline | Yes | Backup, owned |
| ESP32-S3 + Shield v3 (AliExpress) | 2, jumper wires | ACS712; copies vary | Yes | Cheapest; voltage mode |
| [SimpleFOC-microspora](https://docs.simplefoc.com/microspora_landing) | 1, STM32 with encoder on board | Low-side | No | Good one-board option |
| [MKS ESP32 FOC V2.0](https://github.com/makerbase-motor/MKS-ESP32FOC/tree/MKS-ESP32-FOC-V2.0) | 1, two motors | Inline | No | Skip: schematic only |

Two boards won because the shield stacks on the Nucleo, the Nucleo has a debugger, and either half can be swapped; the shield also works with the ESP32-S3. Specs: [3.3](#33-driver-board), [3.4](#34-microcontroller), [3.5](#35-power-supply).

**Chosen components:**
- **Nucleo-F446RE:** STM32 board with a debugger on board; runs SimpleFOC. [estore.st.com](https://estore.st.com/en/nucleo-f446re-cpn.html), 18.66 USD with free shipping.
- **SimpleFOCShield v4.1:** the power stage. It drives the motor phases and measures their current; FOC runs on the microcontroller. [makerfabs.com](https://www.makerfabs.com/simplefocshield-for-arduino.html), 25 USD with shipping.
- **ESP32-S3:** backup microcontroller, owned.
- **24 V power supply:** owned.

## 2.2 Mechanics
- **Disk:** a stiff, light plate with a hub for the motor's bolt pattern and several hole radii, so $r$ can change. Take $I_d$ from CAD; the code assumes a uniform disk.
- **Balance:** the bearing at the rim makes the disk lopsided. Add a counterweight opposite it.
- **Rod:** carbon-fibre or aluminium tube, straighter and stiffer than a print. A clamping hub changes the length; a sliding tip mass changes the inertia.
- **Rod joint:** two small ball bearings spaced along the shaft ([3.6](#36-rod-bearing)).
- **Bearing seats:** [desktop FDM holes print undersize](https://zbotic.in/3d-printing-tolerances-designing-gaps-for-press-fits-threads-and-snap-fits/), and fits [depend on the printer](https://madegooddesigns.com/tools/3d-print-tolerance/). Print a coupon with several bore sizes, start from a 0.1–0.2 mm light fit, and add a bolted retaining plate. [Seat tests](https://scidar.kg.ac.rs/handle/123456789/22640) used PET-G; avoid PLA. Ordered SLS or MJF parts are about twice as accurate as desktop FDM.
- **Frame:** rigid, clamped to the bench, motor axis level. Keep the disk close to the motor face, because the motor's small bearings carry the overhang.

## 2.3 Vision and Raspberry Pi
Latency is the first-order specification and resolution is second. As a reference, a [cart-pole balanced with a low-cost depth camera](https://arxiv.org/html/2606.09237) reports about 27 ms of signal delay without delay compensation.

**Decision:** an **OV9281 module** (1 MP, monochrome, global shutter) with a **79° lens**, bought on AliExpress and connected to the Pi's **MIPI (CSI)** port. It is for the first integration tests; another module can replace it if it falls short. MIPI gives raw frames, exposure in sensor units, per-frame timestamps and possibly a hardware trigger. A USB (UVC) module is simpler but offers only the modes its firmware lists and no trigger.

| Stage | Choice | Why |
|---|---|---|
| Sensor | OV9281, monochrome, global shutter, manual exposure and gain | A rolling shutter skews a moving rod; auto-exposure varies the timing |
| Interface | MIPI on the Pi, raw frames, few buffers | No compression, least delay; list the modes with `rpicam-still --list-cameras` |
| Lens | 79°, low distortion | Frames the full swing circle at about 0.7–0.8 m ([3.7](#37-camera-and-lens)) |
| Light | Bright, constant DC LEDs, matte-black background | Allows exposure of 1 ms or less, avoids mains flicker |
| Markers | Two bright dots on the rod, as far apart as the rod allows, different sizes | Long baseline gives accuracy; size gives identity |
| Detection | Threshold and centroid, in a small region around the predicted position | Cheap, and gives sub-pixel positions |
| Geometry | Undistort the points, then apply a plane homography | Motion is planar, so full 3D pose is unnecessary |
| Angle | $\theta = \mathrm{atan2}$ of marker difference, then $\beta = \theta - \alpha$ using $\alpha$ at the frame's timestamp | `CamTest` uses absolute $\beta$; aligned times avoid a false angle error |
| Estimation | Kalman filter: take the measurement at its capture time, replay the torques sent since | Smooths noise, estimates $\dot\beta$, removes the known delay |

Mount the camera on the rod side so the disk never hides a marker. [Tags solve identity and 6-DoF pose, which we do not need](https://docs.photonvision.org/en/latest/docs/apriltag-pipelines/detector-types.html); blobs are simpler. The HSV pipeline in `stephan/CamTest` needs colour, so a monochrome sensor means moving to brightness thresholds, a small change.

**Chosen components:**
- **OV9281 module with 79° lens:** AliExpress. Look for an M12 lens mount and an exposed FSIN pad.
- **Raspberry Pi:** model to be confirmed (4 or 5).
- **Calibration board:** a printed ChArUco board on a rigid backing.
- **Lighting:** bright, constant LEDs.

### Controlling the camera from the Pi
- **Setup:** set `camera_auto_detect=0` and add the sensor overlay in `/boot/firmware/config.txt`: `dtoverlay=ov9281`, or `dtoverlay=ov9281,arducam` for Arducam boards. Reboot, then check `rpicam-still --list-cameras`. The [Arducam guide](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/Global-Shutter/1MP-OV9281-OV9282/) lists the Pi 4B as supported.
- **Tools:**
  - `rpicam-apps`: command line, for first tests ([docs](https://www.raspberrypi.com/documentation/accessories/camera-software.html)).
  - **Picamera2:** Python, frames as NumPy arrays plus controls and per-frame metadata.
  - **libcamera C++ API:** lowest level.
  - `v4l2-ctl`: raw sensor controls.
  - OpenCV reads frames from Picamera2, not from the camera directly.
- **Settings that matter:** auto-exposure off, manual exposure of about 1 ms or less, fixed gain, a fixed frame rate (set the frame duration), and few buffers read promptly. Picamera2 calls these `AeEnable`, `ExposureTime`, `AnalogueGain` and `FrameDurationLimits`; confirm the names on first use.
- **Timestamps:** use the per-frame sensor timestamp as the capture time, and timestamp the disk-angle samples. Everything runs on the Pi's clock.
- **Trigger (optional):** Raspberry Pi's kernel gained FSIN trigger support for the sensor ([merged 15 October 2025](https://github.com/raspberrypi/linux/pull/6954), overlay `ov9281_trig`, set at boot). The microcontroller could then trigger each frame, so capture times are known on its clock. Untested on this module and on a Pi 4; the module needs an exposed FSIN pad ([pin listing](https://download.kamami.pl/p576986-OV9281_MIPI_Camera_Module_DS_v2.pdf) on an Arducam board).

### Calibrating the camera
1. **Intrinsics:** use OpenCV ([tutorial](https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html), method from [Zhang](https://ieeexplore.ieee.org/document/888718)) with a ChArUco board, which still works when part of it is out of view.
   - Print it flat on a rigid backing.
   - Take 20–40 images at the working distance, tilted and covering the frame edges, in the same video mode and exposure as in operation.
   - `cv2.calibrateCamera` returns the camera matrix ($f_x, f_y, c_x, c_y$) and the distortion coefficients. Aim for about 0.5 px reprojection error or lower, and test on images not used for calibration.
2. **Plane mapping:** place the board in the plane of the rod's markers and compute the homography from pixels to metres.
3. **Rules:** lock the lens focus before calibrating, and redo the calibration after any change of focus, lens or video mode. Save the results in a YAML under `configs/`, as for other parameters.

### Latency
$$\tau \approx \tfrac{1}{2}t_{exposure} + t_{readout} + t_{buffers} + t_{vision} + t_{policy} + t_{link} + \tfrac{1}{2}T_{frame}$$

$t_{buffers}$ is the time frames wait in the camera pipeline and $t_{link}$ the serial link to the microcontroller. From experience, expect roughly 15–45 ms, mostly camera buffering. This is unmeasured: use the LED test in [section 5](#5-bench-checks) and plan for delay-aware control.

*Optional:* Add a temporary rod encoder with a tethered cable, limiting the disk to about one turn each way. It gives ground truth for validating vision and can be removed afterwards.

## 2.4 Wiring
Planned, not yet built. Solid lines are required, dashed lines optional. Click for the [PDF](../documentation/wiring.pdf); the KiCad source is [wiring.kicad_sch](../documentation/wiring.kicad_sch).

[![Wiring schematic](../documentation/wiring.png)](../documentation/wiring.pdf)

| Link | Connection | Note |
|---|---|---|
| Shield on Nucleo | Stacked headers: PWM D6/D10/D5, enable D8, current sense A0/A2 | Solder pads: logic 3.3 V, regulator open |
| 24 V supply | Shield `TB_PWR` | Check polarity |
| Motor | Shield `TB_M1`, three phase wires | Any order |
| Encoder | Shield SPI connector: D11, D12, D13, chip-select D4, VDD, GND | |
| Pi to Nucleo | USB to the ST-LINK port: power, flashing, serial | |
| Pi to Nucleo, optional | UART: GPIO14 → PC11, GPIO15 ← PC10, GND, 330 Ω in series | Both 3.3 V, no level shifter; never 5 V on a Pi pin |
| Camera | MIPI ribbon to the Pi, 22-pin | |
| Camera to Nucleo, optional | Trigger (`XVS`/`FSIN`) and `STROBE` to timer pins | Often 1.8 V: then a level shifter |

**Confirm before power-up:** the encoder cable's pinout and supply voltage (3.3 V or 5 V), the pin order of the shield's SPI connector, the Nucleo CN7 pin numbers and the camera trigger level.

# 3. Key specs per component
## 3.1 Motor
- **Torque constant $K_t$** (Nm/A): torque per amp. The rule $K_t \approx 8.3 / K_V$ ([source](https://community.simplefoc.com/t/question-regarding-power-of-gimbal-motors/1650)) [depends on convention](https://arxiv.org/pdf/2504.20313), and listings are often inconsistent, so measure it.
- **Resistance $R$:** with the voltage, it caps current and so torque, and sets the heat. Gimbal motors are around 10 Ω, which suits small drivers and voltage mode.
- **Continuous and peak torque:** continuous must cover holding without overheating; peak only lasts for bursts.
- **Pole pairs:** entered in the code; they [divide the encoder's usable resolution](https://community.simplefoc.com/t/foc-angle-precision-insufficient-for-50-pole-steppers/1415).
- **Cogging:** the bumpy feel when turning the shaft by hand. It disturbs slow balancing; smoother is better.
- **Speed:** rarely the limit (GM4108H: about 55 rad/s at 20 V).
- **Mechanics:** a reachable shaft end for the encoder magnet, and a rotor bolt pattern for the disk hub.

## 3.2 Disk encoder
- **Type:** absolute magnetic: a chip reads a magnet on the shaft end, so the angle is known at power-up.
- **Resolution:** velocity is the difference of angle readings, so one count becomes a velocity error $\Delta\omega = 2\pi f / 2^{n}$ ($n$ bits, rate $f$). At 1 kHz, 14-bit gives 0.38 rad/s and 12-bit 1.5 rad/s. Expect [1–2 counts of noise](https://community.simplefoc.com/t/measurement-noise-in-as5048a-stm32-simplefocshield-v3/7433).
- **Interface and delay:** SPI is fast, I²C slow. Read noise and delay together: the [AS5600](https://www.infineon.com/assets/row/public/documents/24/49/infineon-as5600-datasheet-en.pdf) is low-noise (0.015–0.043°) because its filter delays readings by 0.29–2.2 ms.
- **Magnet:** diametrically magnetised (poles side by side), centred, at the datasheet's gap (typically 0.5–2 mm).

| Part | Interface | Note |
|---|---|---|
| AS5048A | SPI, 14-bit | Fitted on iFlight gimbal motors |
| [AS5047P](https://www.infineon.com/row/public/documents/24/49/infineon-as5047p-datasheet-en.pdf) | SPI, 14-bit | 0.068° noise, 0.1 ms delay |
| MT6701 | SSI or I²C, 14-bit | Budget option |
| AS5600 | I²C, 12-bit | [SimpleFOC: "not recommended"](https://docs.simplefoc.com/position_sensors) |

Others: see the [SimpleFOC sensor list](https://docs.simplefoc.com/drivers_library).

## 3.3 Driver board
- **Voltage range:** must include your supply (Shield v4.1: up to 35 V).
- **Current rating:** at least 1.5 times the motor's peak current (Shield v4.1: 3–5 A continuous, 8 A peak).
- **Current sensing:** lets the controller hold the current, and so the torque. Without it you get *voltage mode*, $\tau \approx K_t (V - K_t \omega)/R$: workable with high-resistance motors, but torque drifts as the windings warm (about 0.4% per °C), and the $K_t\omega$ term adds damping $K_t^2/R$ that the simulation needs. *Inline* sensing measures continuously and is simplest; *low-side* must be timed with the switching, and [only some microcontrollers support it](https://docs.simplefoc.com/low_side_current_sense).
- **Logic level:** must match the microcontroller (3.3 V for STM32 and ESP32).
- **Protections and documentation:** overcurrent and overtemperature protection, a published pinout and a clear version. AliExpress copies are often older versions.

## 3.4 Microcontroller
- **SimpleFOC support:** [STM32 rated best, ESP32 excellent, Arduino UNO poor](https://docs.simplefoc.com/microcontrollers). STM32F4 and ESP32 class chips run the loop above 5 kHz.
- **Debugging:** a debugger on the board or chip allows pausing and stepping through code.
- **Pi link:** USB serial for about 1 kHz of angle and torque messages. Timestamp every message and measure the round trip.
- **Form factor and pins:** Arduino headers let a shield stack on; the encoder needs SPI, current sensing analogue inputs.

## 3.5 Power supply
At least the highest voltage limit you use and within the driver's range; more voltage allows more current and so more torque. About 2 A covers the peaks in [section 4](#4-minimum-motor-specs).

## 3.6 Rod bearing
| Property | Choose | Why |
|---|---|---|
| Type | Miniature deep-groove ball bearing, 3–8 mm bore | Cheap and standard |
| Seal | Open or metal shield (`ZZ`), not rubber seal (`2RS`) | [Contact seals rub, shields add almost nothing](https://pibsales.com/bearings/sealed-open-and-shielded-bearings-comparison/); [SKF's friction model](https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7) counts seal friction separately |
| Size | As small as the loads allow | Less mass at the rim |
| Count | Two, spaced apart | Resists tilt, keeping the rod in the camera's plane |
| Precision grade (ABEC) | Don't pay extra | It specifies tolerance, not friction |

Start shielded. If the [decay test](#5-bench-checks) shows too much friction, flush the grease and add a drop of light oil. Open bearings [contaminate easily](https://bearingsdirect.com/blog/when-to-use-open-vs-sealed-bearingsand-why-it-matters).

## 3.7 Camera and lens
- **Sensor:** global shutter (all pixels exposed at once), monochrome (more light per pixel, no colour needed), 1280×800 at up to 120 fps ([datasheet](https://cdn.robotshop.com/media/a/adu/rb-adu-109/pdf/arducam-ov9281-1mp-mono-global-shutter-mipi-camera-raspberry-pi-datasheet.pdf)). It has 3 µm pixels on a 1/4″ format, so the sensor is $w \times h = 3.84 \times 2.4$ mm. A 30 fps webcam is out, since frame time alone uses up the budget.
- **Interface:** MIPI delivers the full image raw, without compression. USB 2.0 carries only about 40 MB/s, less than 1280×800 at 120 fps needs, so USB modules compress or lower the resolution.
- **Lens mount:** M12, so the field of view can change. Fixed-focus lenses must lock in place.
- **Field of view:** the tip circle needs a view at least about 0.7 m tall; the sensor's short side is the limit. The focal length $f$ and camera distance $d$ give a view height of $H \approx d\,h/f$, and $\tan(\mathrm{FOV}/2) = s/(2f)$ for a sensor side $s$.

| Lens (diagonal FOV) | Focal length | Distance for 0.7 m view height |
|---|---|---|
| **79° (chosen)** | about 2.7 mm | about 0.8 m |
| 67° | about 3.4 mm | about 1.0 m |
| 48° | about 5.1 mm | about 1.5 m |

Vendors quote the angle differently. If the 79° is horizontal, the distance is about 0.7 m; measure the real view after mounting.
- **Distance:** further is better, with less distortion. A marker offset $\Delta z$ from the calibration plane causes a scale error of about $\Delta z / d$.
- **Lens quality:** low distortion (not fisheye), and an image circle covering at least 1/4″, otherwise the corners go dark.
- **Angle noise:** $\sigma_\theta \approx \sqrt{2}\,\sigma_{px}/d_{px}$, with $d_{px}$ the marker separation in pixels. Differencing at frame rate $f$ multiplies it by $\sqrt{2}f$, which is why the Kalman filter is needed.
- **Motion blur:** the marker smears by about $v\,t_{exposure}$ divided by the size of one pixel on the target. Keep exposure to about 1 ms or less and check the fastest marker speed.
- *Optional:* infrared LEDs with a matching band-pass filter on the lens ignore room light.

## 3.8 Raspberry Pi
- **Model:** the Pi 4B is supported by the camera drivers; a Pi 5 is faster. Both run native Linux (Raspberry Pi OS with `rpicam-apps` and Picamera2).
- **Ports:** CSI for the camera, USB for the microcontroller, Ethernet for the PC (monitoring only; avoid Wi-Fi).
- **Load:** vision, the filter and the policy share the Pi's cores. Python detection in a small region should keep up with 120 fps, but time it on the real hardware.
- **Clock:** take all timestamps on the Pi.

# 4. Minimum motor specs
With $r = 0.1$ m (joint radius), $L = 0.2$ m (rod), $m_d = 0.10$ kg (disk), $m_r = 0.05$ kg (rod), $g = 9.81$ m/s². The counterweight balances the disk, so only the rod's weight loads the motor.

**1. Holding torque.** A vertical rod's weight acts through the joint. With the joint at angle $\alpha$ from the top:

$$\tau_{hold} = m_r g r \sin\alpha \;\le\; m_r g r = 0.05\ \text{Nm}$$

This load can last indefinitely, so it sets the **continuous torque**.

**2. Catching the rod.** A rod tilted by $\theta$ stops falling when the joint accelerates towards the lean at

$$a = g \tan\theta,$$

because then, about the joint, gravity's tipping moment $m_r g \tfrac{L}{2}\sin\theta$ equals the moment from accelerating the rod, $m_r a \tfrac{L}{2}\cos\theta$. The disk needs

$$\tau_{acc} = J\,\frac{a}{r}, \qquad J = \tfrac12 m_d r^2 + m_r r^2 = 0.001\ \text{kg m}^2,$$

treating the rod as a point mass at the joint (a slight overestimate). A 10° tilt needs 0.017 Nm; 30° needs 0.057 Nm.

**3. Peak torque.** Worst case, both add up to about 0.11 Nm. The controller must recover, not just hold, and friction and model errors take a share, so aim for a **peak of at least 0.2 Nm**. Swing-up depends on the controller; test it in simulation with this limit.

**4. Current, voltage and heat.**

$$\tau = K_t I, \qquad I \le \frac{V}{R}, \qquad P = I^2 R$$

The GM4108H lists 0.12–0.18 Nm at 1.5 A, so $K_t \approx 0.1$ Nm/A; its listed speed suggests up to three times more, so measure it. With $K_t = 0.1$ Nm/A and $R = 11\ \Omega$, at standstill (worst case for heat):

| Case | Current | Torque | Heat |
|---|---|---|---|
| Holding | 0.5 A | 0.05 Nm | 3 W |
| Voltage limit 12 V | 1.1 A | 0.11 Nm | 13 W |
| Voltage limit 20 V | 1.8 A | 0.18 Nm | 36 W |

The motor lists at most 25 W, so holding is fine indefinitely and 20 V is for short bursts. The driver needs at least 1.5 × 1.8 ≈ 2.7 A, which the Shield v4.1 covers. Measure $K_t$ first ([bench checks](#5-bench-checks)): it decides the real margin.

# 5. Bench checks
| Claim | Independent check |
|---|---|
| Motor $K_t$ | Lever arm on a kitchen scale, force against current |
| Rod friction | Hold the disk still and release the hanging rod from 30°. A linearly shrinking amplitude means Coulomb friction, an exponential one means viscous |
| Camera latency | The microcontroller toggles an LED in view and timestamps it; the Pi timestamps the frame where it appears ([method](https://ligerbots.org/docs/whitepapers/LigerBots_Camera_Latency_Whitepaper.pdf)) |
| Camera calibration | Reprojection error of about 0.5 px or lower on images not used for calibration; a ruler in the rod's plane, measured through the camera, matches its true length |
| Vision accuracy | Put a marker on the disk and compare the camera angle with the motor encoder |
| Policy on the Pi | Actions from the Pi code match PyTorch's on recorded observations |
| Simulation fidelity | Replay recorded torques in the sim and compare the trajectories |
