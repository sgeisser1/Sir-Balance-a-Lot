# Motor quick start guide

Goal: assemble everything once, run one self-testing sketch, and know whether the motor works.

**Hardware:** Nucleo-F446RE, SimpleFOCShield v4.1, iPower GM4108H-120T with AS5048A encoder, 24 V LED power supply.

**How it works:** you check the wiring unpowered (section 3), then run one sketch (section 5). It tests in six stages and stops at the first failure, so one run also tells you *what* is wrong.

> **Three rules**
> 1. Never plug or unplug anything while 24 V is on. Pulling a motor wire live can destroy the driver.
> 2. No multimeter, no 24 V. Reversed polarity has no protection on this shield.
> 3. The 24 V supply has no current limit. Fit a **2 A fuse** in the + wire, and keep its mains plug or switch within reach.

## 1. Prepare the encoder cable

Connect the same names to each other. Your mapping is correct:

| Encoder plug position | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| **Encoder signal** | CS | SCL | MOSI | MISO | VCC | GND |
| **Shield signal** | CS | SCK | MOSI | MISO | VDD | GND |
| **Shield plug position** | 6 | 5 | 3 | 4 | 2 | 1 |

**Use your second, mirrored cable, and swap only yellow and green.** Mirroring already puts CS, SCK, VCC and GND in the right place. Only the two middle wires are crossed.

1. Cut the **yellow and green** wires in the middle of the cable. Leave the other four alone.
2. Solder yellow to green and green to yellow. Insulate each joint with heat-shrink.
3. Mark end A "ENCODER" and end B "SHIELD".

Result, with both plugs facing the same way:

| Position | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| **End A, encoder** | red: CS | black: SCL | yellow: MOSI | green: MISO | blue: VCC | white: GND |
| **End B, shield** | white: GND | blue: VDD | green: MOSI | yellow: MISO | black: SCK | red: CS |

The colours are confusing: **black is a signal and white is ground.** Trust the continuity check in section 3, not the colours.

> **Do not use the cable that came with the motor.** With its end A at the encoder, encoder VCC lands on shield GND. With end B at the encoder, power is right but all four signals are wrong.

## 2. Assemble (nothing powered)

**Shield solder pads (underside).** Each signal needs exactly one bridge:

| Pad | Set to | Why |
|---|---|---|
| VDD | **3.3V** (you confirmed) | 5 V can damage the Nucleo |
| Enable 8V regulator | **open** (you confirmed) | USB powers the Nucleo |
| pwm A | **6** (not 11 or 13) | 11 and 13 belong to the encoder |
| pwm B | **10** | matches the sketch |
| pwm C | **5** | matches the sketch |
| enable | **8** | without it the motor never switches on |
| Encoder/Hall, current sense, VCC\11, pull-ups | leave as they are | not used here |

**Nucleo jumpers:** JP5 on **U5V** (pins 1-2), JP1 **open**. Both are the factory setting.

**Steps:**
1. Solder on the shield's pin headers if they are missing.
2. Solder two wires to the power pads: `VCC` (+) and `GND` (−). Put the fuse in the + wire. Leave the supply end open for now.
3. Connect the three motor wires to pads `A`, `B`, `C`, **in any order**. The order only changes the direction, and the sketch detects that. Solder the joints or use screw terminals; loose wires are not good enough.
4. Stack the shield on the Nucleo's inner (Arduino) sockets. Check that no pin is offset and that nothing on the underside touches the Nucleo.
5. If the 3-pin PWM cable is plugged into the encoder, remove it. Plug in end A of the 6-pin cable at the encoder and end B at the shield's `SPI` socket. Don't use the 4-pin I2C socket.
6. Clamp the motor so that the rotor turns freely. **No disk or rod yet.** Stick a tape flag on the rotor.

## 3. Go/no-go checks (USB and 24 V unplugged)

Any **no-go** means: stop and fix it first.

### Encoder cable (continuity mode)
Measure from the shield's header pin to the solder joint of the encoder's connector. This tests plugs, cable and shield together.

| From (shield header) | To (encoder) | Go |
|---|---|---|
| D4 | CS | beep |
| D13 | SCL | beep |
| D11 | MOSI | beep |
| D12 | MISO | beep |
| 3.3V | VCC | beep |
| GND | GND | beep |
| each encoder pin | its neighbours | **no** beep |

*If you can reach the AS5048A chip, this check is stronger, because it does not rely on the connector pinout: CS = pin 1, SCL = 2, MISO = 3, MOSI = 4, VCC = 11, GND = 13. Note that MISO comes before MOSI on the chip.*

### Power and motor

| Check | Go | No-go |
|---|---|---|
| Shield `3.3V` to `GND` | no lasting beep | beep: short circuit |
| Shield `5V` to `3.3V` | no beep | beep: VDD pad bridged on both sides |
| Shield `VCC` to `GND` | no lasting beep (a short one is the capacitor charging) | beep: short circuit |
| Motor A-B, B-C, A-C | all three equal, about 11 Ω | one open or different: bad joint |
| Any motor wire to the motor body | open | beep: damaged winding |

If all three motor readings are about 38 Ω, you have the other winding. The motor still runs, but weaker.

### Power supply, on its own
1. Read the label. It must say **constant voltage, 24 V DC**. Constant-current LED drivers and dimmable (pulsed) supplies are a no-go.
2. If it has mains screw terminals, cover them before plugging in.
3. Keep the output leads apart, plug it in, and measure: **23 to 26 V**. A minus sign means the probes are reversed, so swap them, then label the leads + and −.
4. Unplug it, wait until the reading is below 1 V, and connect + to `VCC` and − to `GND`.
5. Check the polarity once more. **Leave the supply unplugged.**

## 4. Software (PlatformIO)

Use native Windows, because WSL2 does not see USB devices without extra setup. Create a project for the board *ST Nucleo F446RE* with the Arduino framework, and replace two files.

**`platformio.ini`**
```ini
[env:nucleo_f446re]
platform = ststm32@19.7.1
board = nucleo_f446re
framework = arduino
lib_deps = askuric/Simple FOC@2.4.0
lib_archive = false
monitor_speed = 115200
```

> **Keep the platform version pinned.** SimpleFOC 2.4.0 does not compile with the newer platforms 20.0.0 and 20.1.0 ([issue 588](https://github.com/simplefoc/Arduino-FOC/issues/588)).

**`src/main.cpp`**
```cpp
/**
 * Motor quick start: staged self-test.
 *
 * Hardware: Nucleo-F446RE + SimpleFOCShield v4.1 + GM4108H-120T with AS5048A.
 * The test stops at the first failure and switches the driver off.
 * Sending any character while the motor runs also switches it off.
 */
#include <Arduino.h>
#include <SPI.h>
#include <SimpleFOC.h>

// --- Wiring (fixed by the shield) -------------------------------------------
constexpr int PIN_PWM_A = 6;
constexpr int PIN_PWM_B = 10;
constexpr int PIN_PWM_C = 5;
constexpr int PIN_ENABLE = 8;
constexpr int PIN_ENCODER_CS = 4;

// --- Motor and limits ---------------------------------------------------------
constexpr int POLE_PAIRS = 11;           // 22 magnets
constexpr float SUPPLY_VOLTAGE = 24.0f;  // [V] replace with your measured value
constexpr float MOTOR_VOLTAGE = 3.0f;    // [V] keep at 3 V for the first run

// --- Test settings --------------------------------------------------------------
constexpr float TEST_TURNS = 5.0f;           // open-loop turns
constexpr float OPEN_LOOP_SPEED = _PI;       // [rad/s] half a turn per second
constexpr float CLOSED_LOOP_SPEED = _2PI;    // [rad/s] one turn per second
constexpr float CLOSED_LOOP_SECONDS = 10.0f;
constexpr float HOLD_SECONDS = 15.0f;

// --- AS5048A registers (datasheet, figure 22) -----------------------------------
constexpr uint16_t REG_CLEAR_ERROR = 0x0001;
constexpr uint16_t REG_DIAGNOSTICS = 0x3FFD;
constexpr uint16_t REG_ANGLE = 0x3FFF;

BLDCMotor motor(POLE_PAIRS);
BLDCDriver3PWM driver(PIN_PWM_A, PIN_PWM_B, PIN_PWM_C, PIN_ENABLE);
MagneticSensorSPI encoder(AS5048_SPI, PIN_ENCODER_CS);

/** Switch the motor off, print the reason and stop here until reset. */
[[noreturn]] void stopTest(const char* reason) {
  digitalWrite(PIN_ENABLE, LOW);  // hardware off first: outputs go high-impedance
  if (motor.enabled) motor.disable();
  Serial.print("\n>>> STOPPED: ");
  Serial.println(reason);
  Serial.println(">>> Driver is off. Press the black reset button to start again.");
  while (true) delay(1000);
}

/** Print PASS, or stop the whole test. */
void require(bool passed, const char* name) {
  if (!passed) stopTest(name);
  Serial.print("PASS  ");
  Serial.println(name);
}

/** Discard everything waiting in the serial input. */
void clearInput() {
  delay(20);
  while (Serial.available()) Serial.read();
}

/** Wait until the user sends a character. */
void waitForUser(const char* prompt) {
  clearInput();
  Serial.print("\n[ACTION] ");
  Serial.println(prompt);
  Serial.println("         Then press Enter.");
  while (!Serial.available()) delay(5);
  clearInput();
}

/** Emergency stop: any character stops the motor. */
void checkAbort() {
  if (Serial.available()) stopTest("stopped by user");
}

/** One 16-bit SPI frame; the answer belongs to the previous command. */
uint16_t transfer(uint16_t command) {
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE1));
  digitalWrite(PIN_ENCODER_CS, LOW);
  delayMicroseconds(1);
  const uint16_t answer = SPI.transfer16(command);
  delayMicroseconds(1);
  digitalWrite(PIN_ENCODER_CS, HIGH);
  SPI.endTransaction();
  delayMicroseconds(1);
  return answer;
}

/** Read one AS5048A register, returning the raw frame with its flag bits. */
uint16_t readRegister(uint16_t address) {
  uint16_t command = address | 0x4000;                      // bit 14: read
  if (__builtin_parity(command)) command |= 0x8000;         // bit 15: even parity
  transfer(command);
  return transfer(0x0000);
}

/** A frame is valid if it is not stuck, has even parity and no error flag. */
bool isValid(uint16_t frame) {
  return frame != 0x0000 && frame != 0xFFFF && !__builtin_parity(frame) &&
         !(frame & 0x4000);
}

/** Stage 1: is the encoder wired correctly and is its magnet in range? */
void testEncoderLink() {
  Serial.println("\n--- Stage 1: encoder link (motor off, do not touch) ---");
  readRegister(REG_CLEAR_ERROR);

  const uint16_t diagnostics = readRegister(REG_DIAGNOSTICS);
  Serial.print("Diagnostics frame: 0x");
  Serial.println(diagnostics, HEX);
  require(isValid(diagnostics), "encoder answers with a valid frame");
  require(diagnostics & (1 << 8), "encoder finished its start-up (OCF)");
  require(!(diagnostics & (1 << 9)), "encoder calculation in range (COF)");
  Serial.print("Magnet gain (AGC, 0-255): ");
  Serial.println(diagnostics & 0xFF);
  if (diagnostics & (3 << 10)) Serial.println("WARN  magnet field too strong or too weak");

  constexpr int SAMPLES = 1000;
  int bad_frames = 0;
  int low = 0;
  int high = 0;
  const int first = readRegister(REG_ANGLE) & 0x3FFF;
  for (int i = 0; i < SAMPLES; i++) {
    const uint16_t frame = readRegister(REG_ANGLE);
    if (!isValid(frame)) {
      bad_frames++;
      readRegister(REG_CLEAR_ERROR);
      continue;
    }
    int difference = (frame & 0x3FFF) - first;
    if (difference > 8192) difference -= 16384;
    if (difference < -8192) difference += 16384;
    low = min(low, difference);
    high = max(high, difference);
  }
  Serial.print("Bad frames: ");
  Serial.print(bad_frames);
  Serial.print(" of 1000, spread at standstill [counts]: ");
  Serial.println(high - low);
  require(bad_frames == 0, "no corrupted frames");
  require(high - low <= 30, "reading is steady (30 counts = 0.66 deg)");
}

/** Stage 2: does one real turn read as one turn? */
void testHandTurn() {
  Serial.println("\n--- Stage 2: one turn by hand (motor off) ---");
  waitForUser("Line the tape mark up with a fixed point.");
  encoder.update();
  const float start = encoder.getAngle();
  clearInput();
  Serial.println("[ACTION] Turn the rotor exactly ONE turn, back to the mark. Then press Enter.");
  while (!Serial.available()) {
    encoder.update();
    delay(1);
  }
  clearInput();
  const float degrees = (encoder.getAngle() - start) * 180.0f / _PI;
  Serial.print("Measured turn [deg]: ");
  Serial.println(degrees, 1);
  require(fabsf(fabsf(degrees) - 360.0f) < 15.0f, "one turn by hand reads 360 deg");
}

/** Stage 3: do the driver, the phases and the pole-pair number work? */
void testOpenLoop() {
  Serial.println("\n--- Stage 3: open loop (motor turns 5 times, 10 s) ---");
  motor.updateMotionControlType(MotionControlType::angle_openloop);
  motor.updateVelocityLimit(OPEN_LOOP_SPEED);
  motor.shaft_angle = 0.0f;
  motor.enable();

  // Hold still first, so the rotor snaps to the field before we measure.
  const uint32_t hold_start = millis();
  while (millis() - hold_start < 1000) {
    motor.move(0.0f);
    motor.loopFOC();
    checkAbort();
  }
  const float start = encoder.getAngle();
  const float target = TEST_TURNS * _2PI;
  const uint32_t move_start = millis();
  while (millis() - move_start < 11000) {
    motor.move(target);
    motor.loopFOC();
    checkAbort();
  }
  const float turns = (encoder.getAngle() - start) / _2PI;
  motor.disable();
  Serial.print("Commanded turns: 5.00, encoder turns: ");
  Serial.println(turns, 2);
  require(fabsf(fabsf(turns) - TEST_TURNS) < 0.1f, "motor followed the open-loop command");
}

/** Stage 4: find the encoder direction and the electrical zero. */
void testAlignment() {
  Serial.println("\n--- Stage 4: alignment (motor moves slightly) ---");
  motor.updateMotionControlType(MotionControlType::velocity);
  motor.target = 0.0f;
  motor.enable();
  require(motor.initFOC() == 1, "motor and encoder aligned");
  if (!motor.pp_check_result) Serial.println("WARN  pole-pair estimate is off, see the line above");
  Serial.print("Electrical zero [rad]: ");
  Serial.println(motor.zero_electric_angle, 3);
}

/** Stage 5: does the speed controller hold one turn per second? */
void testVelocity() {
  Serial.println("\n--- Stage 5: closed loop, 1 turn/s (count 10 turns in 10 s) ---");
  const uint32_t settle_start = millis();
  while (millis() - settle_start < 2000) {
    motor.loopFOC();
    motor.move(CLOSED_LOOP_SPEED);
    checkAbort();
  }
  Serial.println("Start counting NOW");
  const float start = encoder.getAngle();
  float peak_voltage = 0.0f;
  uint32_t loops = 0;
  const uint32_t start_us = micros();
  while (micros() - start_us < CLOSED_LOOP_SECONDS * 1e6f) {
    motor.loopFOC();
    motor.move(CLOSED_LOOP_SPEED);
    peak_voltage = max(peak_voltage, fabsf(motor.voltage.q));
    loops++;
    checkAbort();
  }
  const float seconds = (micros() - start_us) * 1e-6f;
  const float speed = (encoder.getAngle() - start) / seconds;
  Serial.println("Stop counting");
  Serial.print("Mean speed [turns/s]: ");
  Serial.print(speed / _2PI, 3);
  Serial.print(", peak voltage [V]: ");
  Serial.print(peak_voltage, 2);
  Serial.print(", control loop [Hz]: ");
  Serial.println(loops / seconds, 0);
  require(fabsf(fabsf(speed) - CLOSED_LOOP_SPEED) < 0.05f * CLOSED_LOOP_SPEED,
          "speed within 5 % of the target");
}

/** Stage 6: does the motor push back when it is turned by hand? */
void testHold() {
  Serial.println("\n--- Stage 6: position hold, 15 s (push the rotor gently) ---");
  motor.updateMotionControlType(MotionControlType::angle);
  const float hold_angle = motor.shaftAngle();
  float largest_push = 0.0f;
  bool let_go_shown = false;
  const uint32_t start = millis();
  while (millis() - start < HOLD_SECONDS * 1000.0f) {
    motor.loopFOC();
    motor.move(hold_angle);
    if (!let_go_shown && millis() - start > (HOLD_SECONDS - 4.0f) * 1000.0f) {
      Serial.println("LET GO of the rotor");
      let_go_shown = true;
    }
    // The first two seconds are only for coming to a stop.
    if (millis() - start > 2000) {
      largest_push = max(largest_push, fabsf(motor.shaft_angle - hold_angle));
    }
    checkAbort();
  }
  const float error = fabsf(motor.shaft_angle - hold_angle) * 180.0f / _PI;
  motor.disable();
  Serial.print("Largest push [deg]: ");
  Serial.print(largest_push * 180.0f / _PI, 1);
  Serial.print(", final error [deg]: ");
  Serial.println(error, 2);
  require(error < 3.0f, "rotor returned to its position");
}

void setup() {
  pinMode(PIN_ENABLE, OUTPUT);
  digitalWrite(PIN_ENABLE, LOW);  // keep the motor off
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=== Motor quick start self-test ===");

  encoder.init();
  delay(20);
  testEncoderLink();
  testHandTurn();

  waitForUser("Clear the rotor, start the phone video, switch 24 V on (POWER LED lit).");
  SimpleFOCDebug::enable(&Serial);
  driver.voltage_power_supply = SUPPLY_VOLTAGE;
  driver.voltage_limit = 2.0f * MOTOR_VOLTAGE;
  require(driver.init() == 1, "PWM driver initialised");
  motor.linkSensor(&encoder);
  motor.linkDriver(&driver);
  motor.torque_controller = TorqueControlType::voltage;
  motor.voltage_limit = MOTOR_VOLTAGE;
  motor.voltage_sensor_align = MOTOR_VOLTAGE;
  motor.velocity_limit = CLOSED_LOOP_SPEED;
  motor.PID_velocity.P = 0.1f;
  motor.PID_velocity.I = 2.0f;
  motor.PID_velocity.D = 0.0f;
  motor.LPF_velocity.Tf = 0.02f;
  motor.P_angle.P = 5.0f;
  require(motor.init() == 1, "motor initialised");

  testOpenLoop();
  testAlignment();
  testVelocity();
  testHold();
  Serial.println("\n=== ALL STAGES PASSED. Driver is off. Switch 24 V off. ===");
}

void loop() {}
```

Build it now, before you connect anything. If the upload later fails, install ST's ST-LINK USB driver.

## 5. Run

1. Plug in **USB only**. The red LED LD3 on the Nucleo lights up.
2. Upload, open the serial monitor (115200 baud), and press the black reset button.
3. Follow the prompts. **Plug in 24 V only when the sketch asks for it.** The shield's POWER LED lights up.
4. **To stop:** press any key in the monitor. During stage 4 the key is not read, so unplug 24 V instead.
5. **When finished:** unplug 24 V, wait until the POWER LED is off, then unplug USB.

Smoke, a smell, a hot chip or a steadily lit FAULT LED: unplug 24 V immediately.

### What you should see

Do not only trust the word PASS. The last column is your own evidence.

| Stage | What happens | The sketch checks | **You check** |
|---|---|---|---|
| 1. Encoder link | nothing moves | valid frames, no errors, steady reading | – |
| 2. Hand turn | you turn the rotor once | reads 360° ± 15° | you made exactly one turn |
| 3. Open loop | 5 slow turns | encoder counts 5.0 ± 0.1 | tape passes 5 times in 10 s |
| 4. Alignment | small move forward and back | motor and encoder agree | library prints `PP check: OK!` |
| 5. Closed loop | 1 turn per second | speed within 5 % | **10 turns in 10 s** on a phone video |
| 6. Hold | resists your finger for 15 s | returns to within 3° | it pushes back and springs back |

**Success** = the sketch prints `ALL STAGES PASSED` **and** your counts in stages 2, 3 and 5 match. The library line `No current sense` is expected.

At 3 V and 11 Ω the motor draws at most about 0.55 A per phase. It should get no more than lukewarm.

## 6. If a stage fails

| Failure | Likely cause | Fix |
|---|---|---|
| 1: frame is `0x0` or `0xFFFF` | encoder has no power, or MISO/MOSI are swapped | repeat the cable check |
| 1: other invalid frame, or corrupted frames | loose plug, bad joint | reseat; shorten the cable |
| 1: reading not steady | rotor moved, or the encoder supply is marginal | keep it still; then see below |
| 1: COF, or magnet warning | magnet too far away or off-centre | check how the encoder is mounted |
| 2: not 360° | turn was not exact | repeat it; if it stays wrong, check the magnet |
| 3: encoder turns about 0, rotor still | no 24 V, enable or pwm pad not bridged, open motor wire | POWER LED, pads, motor resistance |
| 3: rotor buzzes or jerks | one phase not connected | motor joints, pwm pads |
| 3: rotor turned smoothly, but not 5 turns | wrong pole-pair number | `POLE_PAIRS` × commanded turns ÷ real turns |
| 4: `Failed to notice movement` | rotor blocked, or 24 V missing | free the rotor |
| 5: too slow | friction, or a 38 Ω motor | set `MOTOR_VOLTAGE` to 6 |
| No serial output | wrong port or baud rate | 115200, press reset |

**Unsteady encoder at 3.3 V.** The AS5048A accepts 3.3 V only if its pins 11 and 12 are joined on the encoder board. Some owners of this motor report jitter at 3.3 V. Trying 3.3 V first is safe either way. If it is unsteady, unplug everything and test pins 11 and 12 for continuity:
- **Joined:** 3.3 V is right, so look for a wiring problem. **Never use 5 V; it can destroy the encoder.**
- **Not joined:** the board is made for 5 V. Move only the VCC wire from the shield plug to the Nucleo's +5V (CN7 pin 18). The signals stay at 3.3 V, so the Nucleo is safe.

## 7. After it passes

- **Do not raise the voltage limit yet.** Go to 6 V first, and never above 20 V, the motor's test voltage.
- Next step: add current sensing, so that you command torque instead of voltage. Check which `Current sense` pads are bridged first.
- Mount the disk only after that, with a guard around it.

## Sources
- [Shield v4.1 schematic and board files](https://github.com/simplefoc/Arduino-SimpleFOCShield), [v4 solder pads](https://docs.simplefoc.com/pads_soldering_v4)
- [AS5048A datasheet](https://cdn.sparkfun.com/assets/e/d/e/1/d/AS5048_DS000298_4-00.pdf): pins (p. 4), supply (p. 10), registers (p. 17)
- [Nucleo-64 manual UM1724](um1724-stm32-nucleo64-boards-mb1136-stmicroelectronics.pdf): power (section 7.5), F446RE pins (table 19)
- [GM4108 specification](GM4108%20Encoder_EN.pdf)
- Owner reports on [cable and supply voltage](https://community.simplefoc.com/t/ipower-motor-and-spi-wiring/323)
