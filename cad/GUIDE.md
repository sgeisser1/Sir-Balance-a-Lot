# Test rig guide
How to view, print and assemble the first test rig. The model is [test_rig.FCStd](test_rig.FCStd); the overview is in the [README](README.md).

- [The three variants](#1-the-three-variants)
- [Viewing them in FreeCAD](#2-viewing-the-variants-in-freecad)
- [Parts and hardware](#3-parts-and-hardware)
- [Printing](#4-printing)
- [Assembling the bearing variant](#5-assembling-the-bearing-variant)
- [Locking the rod](#6-locking-the-rod-variant-b)
- [The one-piece part](#7-the-one-piece-part-variant-c)
- [If something does not fit](#8-if-something-does-not-fit)

# 1. The three variants
| | A: free rod | B: locked rod | C: one piece |
|---|---|---|---|
| Printed parts | `Disk` + `Rod` | `Disk` + `Rod` (same parts as A) | `DiskRodFixed` |
| Rod | turns on two ball bearings | locked every 45° by one extra screw | part of the disk, at 30° |
| Beta is known to | not known, it is measured | about ±0.5° | the printer's accuracy, no play |
| Use | the real system | camera test at many angles | ground truth for the camera test |

**A, free rod.** The motor is black, the bracket dark grey.

<img src="images/assembly.png" alt="Variant A" width="330">

**B, locked rod.** The same parts with the red index screw (7) added, here at beta = 45°. Screw 5 is the hinge.

<img src="images/variant_index.png" alt="Variant B" width="330">

**C, one piece.** Disk and rod are one print, and the rod lies in the plane of the disk front face.

<img src="images/disk_rod_fixed.png" alt="Variant C" width="520">

All three carry the same marks: a calibration point at the disk center and at 90°, 180° and 270° on the hinge radius, fine lines from each point to the center, a fine center line along the rod, and a hole at the rod tip for a marker screw. The fourth point of the cross is the hinge itself.

# 2. Viewing the variants in FreeCAD
There is **one file** for everything: open `cad/test_rig.FCStd` (FreeCAD 0.21 or newer). The variants are objects in the model tree on the left, shown or hidden with the **space bar**.

| Tree entry | What it is |
|---|---|
| `Params` | spreadsheet with every dimension |
| `Rotating_alpha` | the turning parts of A and B: `Disk`, `Rod` and the bearing placeholder |
| `MotorBracket` | the bracket |
| `Motor_GM4108H_ref` | motor placeholder, not printed |
| `DiskRodFixed` | variant C, hidden when the file opens |

| To see | Do this |
|---|---|
| Variant A | Nothing, this is the view when the file opens. |
| Variant B | Double-click `Params`, set `beta_deg` to 0, 45, 90, ... 315, close the spreadsheet and press F5. |
| Variant C | Select `Rotating_alpha` and press space to hide it. Select `DiskRodFixed` and press space to show it. |
| The disk turned | Set `alpha_deg` in `Params` and press F5. |
| How a part is built | Expand a body, e.g. `Disk`. Each step is one named feature with one sketch (`BearingBore`, `IndexHoles`, ...). Double-click a sketch to see its dimensions. |

Screws, nuts and inserts are not modelled in the file. They only appear in the pictures of this guide.

The front of the rig points along +X, so use the **Right** view (key 3) to look at it from the camera side.

# 3. Parts and hardware
**Printed**

| Part | File | For |
|---|---|---|
| Disk | `print/disk.stl` | A, B |
| Rod | `print/rod.stl` | A, B |
| Disk with fixed rod | `print/disk_rod_fixed.stl` | C |
| Motor bracket | `print/motor_bracket.stl` | all |

<img src="images/disk_front.png" alt="Disk front" width="420"> <img src="images/disk_back.png" alt="Disk back" width="420">

*Disk, front and back. The back has the hub for the bearings and a recess for the motor shaft.*

<img src="images/rod_back.png" alt="Rod back" width="420"> <img src="images/motor_bracket.png" alt="Bracket" width="420">

*Rod from the back with its two small bosses, and the bracket from behind.*

**Bought**

| No. in the pictures | Part | Count | For |
|---|---|---|---|
| 2 | M3 heat-set insert, about 4 mm long | 8 | B |
| 3 | Ball bearing 623ZZ (3 x 10 x 4 mm) | 2 | A, B |
| 5 | Screw M3x20, cylinder head | 1 | A, B |
| 6 | M3 lock nut (with nylon ring) | 1 | A, B |
| 7 | Screw M3x10, cylinder head | 1 | B |
| | Screw M3x6, cylinder head (disk to motor) | 4 | all |
| | Screw M3x8 (bracket to motor) | 4 | all |
| | Sheet-metal screw 2.9 mm, short (marker) | 1 for A/B, 2 for C | all |
| | Wood screws up to 4 mm or a clamp (bracket to table) | 2 | all |

# 4. Printing
- **Material:** PLA, 0.2 mm layers, 3 walls, about 25% infill.
- **Orientation:** the STL files are already turned the right way. Disk, rod and the one-piece part lie with the **marked front face on the bed**; the bracket stands on its foot plate. No part needs supports.
- **Bed:** a textured plate gives a matt front face, which reflects less light into the camera.
- **Before the disk:** measure your inserts and set `insert_hole_d` (now 4.0 mm) and `insert_hole_h` (now 5.0 mm) in `Params`, then export `disk.stl` again.
- **Contrast:** the marks are 0.4 mm deep grooves in the same colour. If the camera does not see them well, run a fine marker pen through them.

# 5. Assembling the bearing variant
This builds variant A. Variant B is the same build plus one screw ([section 6](#6-locking-the-rod-variant-b)).

<img src="images/hinge_exploded.png" alt="Hinge, exploded" width="760">

*1 disk (cut away around the hinge), 2 inserts, 3 bearings, 4 rod, 5 screw M3x20, 6 lock nut, 7 index screw M3x10 (variant B only).*

<img src="images/hinge_section.png" alt="Hinge, section" width="400">

*Section through the finished hinge, front on the right. 8 is the collar on the back of the rod.*

**How the hinge works.** The screw (5) clamps four things into one turning block: the rod (4), its collar (8), the inner rings of both bearings (3) and the nut (6). The outer rings sit in the disk (1). The collar touches only the inner ring, so nothing rubs, and it keeps the rod 1 mm off the disk.

**Steps**

1. **Inserts (2), only needed for variant B.** Lay the disk with the front face up. Press the 8 inserts into the holes around the hinge with a soldering iron at about 220 °C. Push straight and stop when they are flush or slightly below the surface. An insert that stands proud will rub on the rod.
2. **Bearings (3).** From the front, press the first bearing into the bore until it sits on the floor, then the second until it is flush with the front face. Press on the **outer ring** only, for example with a flat piece of wood or in a vice. Never hammer on the inner ring.
3. **Rod (4).** Hold the rod with the center line facing you and the two bosses facing the disk. The short end with the second hole is the tail.
4. **Screw (5).** Push the M3x20 through the hinge hole of the rod, through the collar and both bearings.
5. **Nut (6).** Fit the lock nut from the back and tighten it against the inner ring until the rod has no play along the screw. Firm is enough.
6. **Check.** Flick the rod. It should swing freely for several seconds and stay parallel to the disk. If it stops quickly, see [section 8](#8-if-something-does-not-fit).
7. **Marker.** Turn the sheet-metal screw into the hole at the rod tip.
8. **Motor and bracket.** Do this after the hinge, because the nut is easier to reach with the disk on the bench.

<img src="images/motor_exploded.png" alt="Motor, exploded" width="760">

*1 bracket, 2 motor, 3 disk, 4 four screws M3x8 from behind, 5 four screws M3x6 from the front.*

   - Screw the bracket to the **encoder side** of the motor (bolt circle 26 mm) with four M3x8. The large off-center hole is for the connector; turn the motor in 90° steps until it lines up.
   - Screw the disk to the **turning side** (bolt circle 30 mm) with four M3x6. Swing the rod aside to reach them. **Do not use longer screws:** the thread is only 3 mm deep, and a longer screw bottoms out before it clamps the disk.
   - Fix the bracket at the **edge of the table**, with the motor and disk overhanging. The motor axis is only 40 mm above the table, so the rod must be able to swing below the table top.

# 6. Locking the rod (variant B)
1. Turn the rod until the hole in its tail sits over one of the 8 inserts.
2. Screw in the M3x10 (7) and tighten it lightly. The boss under the tail has 0.2 mm of air to the disk, so the screw bends the tail by that much. This is intended.
3. For the best repeatability, push the rod in the same direction every time while tightening.

Beta is 0° with the rod pointing straight away from the disk center, and grows counter-clockwise in 45° steps, seen from the front. The tail points at one of the short lines around the hinge, which shows the position at a glance.

The expected accuracy is about ±0.5°: the tail hole is 3.2 mm for a 3 mm screw, 12 mm from the hinge. This is an estimate from the dimensions, not yet measured. Use variant C when the angle must be certain.

To go back to variant A, remove the index screw.

# 7. The one-piece part (variant C)
Nothing to assemble: screw it to the motor like the disk, and turn a marker screw into the two small holes at the hinge and at the rod tip.

The angle is `beta_fixed_deg` in `Params` (30°). For another angle, change the value, press F5 and export `DiskRodFixed` again.

The rod is flush with the disk front face here, while in variants A and B it sits 1 mm in front of the disk and is 5 mm thick. Keep this in mind when the camera calibration plane matters.

# 8. If something does not fit
| Symptom | Cause | Fix |
|---|---|---|
| Bearings do not go in by hand force | Printed bore too small | Raise `bearing_fit` by 0.1 mm and print the disk again, or scrape the bore lightly |
| Bearings fall out | Bore too large | Lower `bearing_fit`, or put a drop of superglue on the outer ring only |
| Rod stops quickly after a flick | Nut or collar touches the outer ring, or the nut is far too tight | Loosen the nut slightly; check that the bearing is flush with the front face |
| Rod rubs on the disk | An insert stands proud, or the bearing is not fully seated | Press the insert or bearing in further |
| Rod wobbles out of the plane | Nut too loose, or only one bearing fitted | Tighten the nut; fit both bearings |
| Insert spins or pulls out | Hole too large for this insert | Lower `insert_hole_d` |
| Disk is loose on the motor | Screws longer than 6 mm bottom out | Use M3x6 |
