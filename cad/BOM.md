# Test rig: parts list and checks before the build
What to print, what to buy and what to check first. Assembly is in the [guide](GUIDE.md).

## 1. Check before printing
Do these first; each one can change a printed part.

| # | Check | How | If it does not match |
|---|---|---|---|
| 1 | **Heat-set inserts:** outside diameter 4.6 mm, length up to 5.7 mm | Measure one insert with calipers | With 5 mm outside diameter the hole is too tight: raise `insert_hole_d` in `Params` and export `disk.stl` and `fit_test.stl` again |
| 2 | **Fits on your printer** | Print `fit_test.stl` first (4 g, a few minutes). Try a bearing, an insert, an M3 screw head and the marker screw in it | Bearing too tight or loose: change `bearing_fit` by 0.1 mm. Screw head does not sink in: raise `m3_head_d`. Then export the STL files again |
| 3 | **Thread depth on the encoder side of the motor:** at least 3.5 mm | Push the depth rod of the calipers into one of the four holes on the 26 mm circle. An M3x8 through the 5 mm bracket plate reaches 3 mm into the thread | If the hole is shallower, the screw bottoms out before it clamps: put an M3 washer under each screw head |
| 4 | **Tip weight** | The rod is 5 mm thick and passes 1 mm in front of the disk | The M5 screw must not stick out at the back of the rod. Turn it in until it is flush with the back, then tighten the nuts against the front of the rod. A screw that sticks out hits the disk when the rod swings over it |

Already checked: the motor connectors (11 x 6 mm) pass the cable window (14 x 9 mm), and the cable exit of the motor lies between two screw holes like the window.

## 2. Print
PLA, 0.2 mm layers, 3 walls, 25% infill, no supports. The STL files are already turned the right way and are closed, printable solids.

| Order | File | Count | Lies on | Size [mm] | PLA, about |
|---|---|---|---|---|---|
| 1 | `print/fit_test.stl` | 1 | front face | 36 x 16 x 9.2 | 4 g |
| 2 | `print/motor_bracket.stl` | 1 | foot plate | 75 x 60 x 67 | 30 g |
| 3 | `print/disk_rod_fixed.stl` | 1 | flat back | 202 x 120 x 15.2 | 80 g |
| 4 | `print/disk.stl` | 1 | marked front face | 120 x 120 x 9.2 | 70 g |
| 5 | `print/rod.stl` | 1 | marked front face | 122 x 10 x 6 | 6 g |

The one-piece part (3) and the bracket are enough for the first camera test with a known angle; disk and rod (4, 5) are the bearing variant.
The weights are estimates.

## 3. Buy or collect
| Part | Standard | Bracket | One-piece variant | Bearing variant | Total |
|---|---|---|---|---|---|
| Screw M3x8, cylinder head (bracket to motor) | ISO 4762 | 4 | | | **4** |
| Screw M3x6, cylinder head (disk to motor) | ISO 4762 | | 4 | 4 | **4** (the same four, only one disk is on the motor) |
| Ball bearing 623ZZ, 3 x 10 x 4 mm | | | | 2 | **2** |
| Screw M3x20, cylinder head (hinge) | ISO 4762 | | | 1 | **1** |
| Lock nut M3 with nylon ring (hinge) | DIN 985 | | | 1 | **1** |
| Heat-set insert M3, 4.6 mm outside, 5.7 mm long (locking) | | | | 5 | **5** |
| Screw M3x10, cylinder head (locking) | ISO 4762 | | | 1 | **1** |
| Washer M3, 7 mm outside, 0.5 mm thick (locking) | DIN 125 | | | 2 | **2** |
| Screw M5x16 with 2 nuts M5 (tip weight and marker) | | | | 1 | **1** |
| Marker screw, see below | | | 2 | | **2** |
| Screw clamp, or 2 wood screws up to 4 mm | | 1 | | | **1** |

**Marker screw.** The holes are 2.4 mm wide. Either a sheet-metal screw 2.9 mm, or an M3 screw turned straight into the plastic, which cuts its own thread. They are only in the one-piece part, where the rod is 15.2 mm thick, so any length up to 15 mm fits.

**Tip weight.** The rod of the bearing variant has a 4.5 mm hole at its tip instead. An M5 screw cuts its own thread in it; two nuts on the screw add weight and lock it against the rod. Together about 5.6 g, more than the printed rod (4 g). The weight makes gravity win over the friction of the cheap bearings, so the rod does not stick to the disk when it is almost upright. The screw head is the tip marker for the camera.

**Not on the list because already there:** motor GM4108H with encoder, PLA.

Good to have as spares: a few more M3x6 and M3x8, one more bearing, a few more inserts.

## 4. Tools
- Hex key 2.5 mm (M3 cylinder head screws)
- Spanner or pliers 5.5 mm (lock nut)
- Soldering iron, about 220 °C (inserts)
- Calipers
- Flat piece of wood or a vice (pressing in the bearings)
- Fine marker pen, if the printed marks need more contrast for the camera

## 5. Check after assembly
| Check | Expected |
|---|---|
| Flick the free rod | Swings for several seconds, stays parallel to the disk, no scraping |
| Turn the rod once around by hand | The lock nut at the back does not touch the edge of its hole; the tip weight screw clears the disk |
| Lock the rod at 0° and at 180° | The rod center line points along the disk line through the hinge |
| Weigh disk and rod before mounting | Enter the values in `MEASURED_MASS` in `export_urdf.py` and run it, so the simulation uses real masses |
