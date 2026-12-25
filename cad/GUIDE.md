# Test rig guide
How to view, print and assemble the first test rig. The model is [test_rig.FCStd](test_rig.FCStd); the overview is in the [README](README.md), the shopping list and the checks before printing in the [parts list](BOM.md).

- [The two variants](#1-the-two-variants)
- [Viewing them in FreeCAD](#2-viewing-the-variants-in-freecad)
- [Parts and hardware](#3-parts-and-hardware)
- [Printing](#4-printing)
- [Assembling the bearing variant](#5-assembling-the-bearing-variant)
- [Locking the rod](#6-locking-the-rod)
- [The one-piece part](#7-the-one-piece-part)
- [If something does not fit](#8-if-something-does-not-fit)

# 1. The two variants
| | Bearing variant | One-piece variant |
|---|---|---|
| Printed parts | `Disk` + `Rod` | `DiskRodFixed` |
| Rod | turns freely on two ball bearings; one extra screw locks it every 45° | part of the disk, at 30° |
| Beta is known to | free: not known, it is measured. Locked: about ±0.5° | the printer's accuracy, no play |
| Use | the real system, and camera tests at many angles | ground truth for the camera test |

## Bearing variant
The motor is black, the bracket dark grey, the bearings orange and the inserts for the locking screw yellow.

<img src="images/assembly.png" alt="Bearing variant, front" width="330"> <img src="images/assembly_back.png" alt="Bearing variant, back" width="330">

*Free rod, from the front and from behind. Nothing holds the rod but the hinge screw.*

<img src="images/lock_45.png" alt="Locked at 45 degrees" width="330"> <img src="images/lock_135.png" alt="Locked at 135 degrees" width="390">

*The same parts with the rod locked at beta = 45° and at 135°. 5 is the hinge screw, 7 the red locking screw.*

The disk has 5 inserts, all on the inner side of the hinge. The rod has a locking hole on each side of the hinge, so these 5 inserts give all 8 angles ([section 6](#6-locking-the-rod)). With no inserts on the outer side, the hinge sits 50 mm from the disk center, close to the rim.

## One-piece variant
Disk and rod are one print. The rod front face stands 6 mm above the disk front face, exactly as in the bearing variant (1 mm gap plus 5 mm rod). The back is flat.

<img src="images/disk_rod_fixed.png" alt="One piece, front" width="300"> <img src="images/disk_rod_fixed_back.png" alt="One piece, back" width="300">

## Marks on both variants
A calibration point at the disk center and at 90°, 180° and 270° on the hinge radius, fine lines from each point to the center, a fine center line along the rod, and a hole at the rod tip: for a marker screw in the one-piece part, for the M5 tip weight in the bearing variant. The fourth point of the cross is the hinge itself.

# 2. Viewing the variants in FreeCAD
There is **one file** for everything: open `cad/test_rig.FCStd` (FreeCAD 0.21 or newer). The variants are objects in the model tree on the left, shown or hidden with the **space bar**.

| Tree entry | What it is |
|---|---|
| `Params` | spreadsheet with every dimension |
| `Rotating_alpha` | the turning parts of the bearing variant: `Disk`, `Rod` and the bearing placeholder |
| `MotorBracket` | the bracket |
| `Motor_GM4108H_ref` | motor placeholder, not printed |
| `DiskRodFixed` | the one-piece variant, hidden when the file opens |

| To see | Do this |
|---|---|
| Bearing variant | Nothing, this is the view when the file opens. |
| The rod at another angle | Double-click `Params`, set `beta_deg` to 0, 45, 90, ... 315, close the spreadsheet and press F5. |
| One-piece variant | Select `Rotating_alpha` and press space to hide it. Select `DiskRodFixed` and press space to show it. |
| The disk turned | Set `alpha_deg` in `Params` and press F5. |
| How a part is built | Expand a body, e.g. `Disk`. Each step is one named feature with one sketch (`BearingBore`, `IndexHoles`, ...). Double-click a sketch to see its dimensions. |

Screws, nuts and inserts are not modelled in the file. They only appear in the pictures of this guide.

The front of the rig points along +X, so use the **Right** view (key 3) to look at it from the camera side.

# 3. Parts and hardware
**Printed**

| Part | File | Variant |
|---|---|---|
| Disk | `print/disk.stl` | bearing |
| Rod | `print/rod.stl` | bearing |
| Disk with fixed rod | `print/disk_rod_fixed.stl` | one-piece |
| Motor bracket | `print/motor_bracket.stl` | both |

<img src="images/disk_front.png" alt="Disk front" width="420"> <img src="images/disk_back.png" alt="Disk back" width="420">

*Disk, front and back. The disk is 9.2 mm thick, as deep as the two bearings plus a 1.2 mm floor, so the back is flat. It only has the hole behind the bearings and a recess for the motor shaft.*

<img src="images/rod_back.png" alt="Rod back" width="60"> <img src="images/motor_bracket_front.png" alt="Bracket front" width="380"> <img src="images/motor_bracket.png" alt="Bracket back" width="380">

*Rod from the back with the collar around the hinge hole, and the bracket from the front and from behind.*

The bracket has a window of 14 x 9 mm for the two motor cables (their connectors need 11 x 6 mm). It is turned by 45° and sits between two motor screws, where the cables leave the motor. The bracket also has a flat foot of 50 x 60 mm behind the short ribs for a screw clamp.

**Bought**

| No. in the pictures | Part | Count | Variant |
|---|---|---|---|
| 2 | M3 heat-set insert, standard size: 4.6 mm outside, 5.7 mm long | 5 | bearing, for locking |
| 3 | Ball bearing 623ZZ (3 x 10 x 4 mm) | 2 | bearing |
| 5 | Screw M3x20, cylinder head | 1 | bearing |
| 6 | M3 lock nut (with nylon ring) | 1 | bearing |
| 7 | Screw M3x10, cylinder head | 1 | bearing, for locking |
| 9 | M3 washer, 7 mm outside, 0.5 mm thick (DIN 125) | 2 | bearing, for locking |
| | Screw M3x6, cylinder head (disk to motor) | 4 | both |
| | Screw M3x8 (bracket to motor) | 4 | both |
| | Tip weight: screw M5x16 with 2 nuts M5 | 1 | bearing |
| | Marker screw: sheet-metal screw 2.9 mm or M3 | 2 | one-piece |
| | Screw clamp, or 2 wood screws up to 4 mm (bracket to table) | 1 | both |

# 4. Printing
- **First:** print `print/fit_test.stl`, a small block with the bearing bore, an insert hole, a screw counterbore and a marker hole, and try the hardware in it ([parts list](BOM.md#1-check-before-printing)).
- **Material:** PLA, 0.2 mm layers, 3 walls, about 25% infill.
- **Orientation:** the STL files are already turned the right way. Disk and rod lie with the **marked front face on the bed**. The one-piece part lies on its **flat back**, with the marks on top. The bracket stands on its foot plate. No part needs supports.
- **Size:** the one-piece part is 202 x 120 mm and fits the P1S bed.
- **Cable window:** `conn_w` x `conn_h` is 14 x 9 mm. The measured connectors need 11 x 6 mm, which leaves 1.5 mm of air all around. `conn_angle` (45°) and `conn_r` (20 mm) place it over the cable exit of the motor.
- **Bed:** a textured plate gives disk and rod a matt front face, which reflects less light into the camera.
- **Before the disk:** check your inserts. The holes are made for the standard M3 insert, 4.6 mm outside and 5.7 mm long: hole 4.0 mm wide (`insert_hole_d`) and 6.7 mm deep (`insert_hole_h`). Shorter inserts of the same diameter fit too. Inserts with 5 mm outside diameter need a wider hole: change `insert_hole_d` and export `disk.stl` again.
- **Contrast:** the marks are 0.4 mm deep grooves in the same colour. If the camera does not see them well, run a fine marker pen through them.

# 5. Assembling the bearing variant
This builds the free-turning rod. Locking it takes one more screw ([section 6](#6-locking-the-rod)).

<img src="images/hinge_exploded.png" alt="Hinge, exploded" width="760">

*1 disk (cut away around the hinge), 2 inserts, 3 bearings, 4 rod, 5 screw M3x20, 6 lock nut, 7 locking screw M3x10 and 9 two washers (both only to lock the rod).*

<img src="images/hinge_section.png" alt="Hinge, section" width="400">

*Section through the finished hinge with the rod locked, front on the right. 8 is the collar on the back of the rod. For a free rod, 7 and 9 are left out.*

**How the hinge is held together**

- **Bearings in the disk:** the two bearings (3) are pressed into one bore, 10 mm wide and 8 mm deep, from the front. The printed bore holds their outer rings by friction. At the back they rest on a 1.2 mm floor with an 8 mm hole, so they cannot be pushed through; the floor carries the outer ring on a 1 mm wide edge. The floor is part of the flat disk back (`disk_t` = bearings + floor). At the front nothing but the press fit holds them, which is enough because no force pulls the rod away from the disk. If a bore prints too large, a drop of superglue on the outer ring fixes it.
- **Screw to the bearings:** the M3x20 (5) passes through the 3 mm bores of both inner rings, which fit an M3 screw closely. The lock nut (6) pulls everything on the screw together into one turning block: screw head, rod (4), collar (8), inner ring, inner ring, nut. The rod is held by this clamping alone.
- **Why it turns freely:** the collar is 5 mm wide and touches only the inner ring. It also keeps the rod 1 mm off the disk. The nut sits inside the 8 mm hole of the floor and turns with the rod. It is 6.4 mm across its corners, so it has about 0.8 mm of air all around, and it sticks out 2.8 mm at the back, enough for a 5.5 mm spanner.
- **Locking:** the screw (7) goes through a rod hole and two washers (9) into an insert (2). The washers fill the 1 mm gap, so the rod is not bent. Without them the rod has the full 1 mm of air to the disk.

**Steps**

1. **Inserts (2), only needed to lock the rod.** Lay the disk with the front face up. Press the 5 inserts into the holes around the hinge with a soldering iron at about 220 °C. Push straight and stop when they are flush or slightly below the surface. An insert that stands proud will rub on the rod.
2. **Bearings (3).** From the front, press the first bearing into the bore until it sits on the floor, then the second until it is flush with the front face. Press on the **outer ring** only, for example with a flat piece of wood or in a vice. Never hammer on the inner ring.
3. **Rod (4).** Hold the rod with the center line facing you and the collar facing the disk. The hinge hole is the middle one of the three holes at the short end, the one with the collar.
4. **Screw (5).** Push the M3x20 through the hinge hole of the rod, through the collar and both bearings.
5. **Nut (6).** Fit the lock nut from the back and tighten it against the inner ring until the rod has no play along the screw. Firm is enough.
6. **Check.** Flick the rod. It should swing freely for several seconds and stay parallel to the disk. If it stops quickly, see [section 8](#8-if-something-does-not-fit).
7. **Tip weight.** Put two M5 nuts on the M5 screw and turn the screw into the hole at the rod tip from the front; it cuts its own thread. Stop when it is flush with the back of the rod: if it sticks out, it hits the disk when the rod swings over it. Then tighten the first nut against the rod and the second against the first. The screw head is the tip marker.
8. **Motor and bracket.** Do this after the hinge, because the nut is easier to reach with the disk on the bench.

<img src="images/motor_exploded.png" alt="Motor, exploded" width="760">

*1 bracket, 2 motor, 3 disk, 4 four screws M3x8 from behind, 5 four screws M3x6 from the front.*

   - Feed both motor cables through the slanted window, then screw the bracket to the **encoder side** of the motor (bolt circle 26 mm) with four M3x8. The cable exit lies between two screw holes, like the window; turn the motor in 90° steps until both line up.
   - Screw the disk to the **turning side** (bolt circle 30 mm) with four M3x6. Swing the rod aside to reach them. The heads sit in 6.5 mm wide counterbores (head 5.5 mm) and end 2.7 mm below the disk surface. **Do not use longer screws:** the thread is only 3 mm deep, and a longer screw bottoms out before it clamps the disk.
   - Fix the bracket at the **edge of the table** with a screw clamp on the flat foot, with the motor and disk overhanging. The motor axis is only 40 mm above the table, so the rod must be able to swing below the table top.

# 6. Locking the rod
The rod has a locking hole 12 mm on each side of the hinge: the **tail hole** at the short end, and the **inner hole** between the hinge and the tip. One of the two always sits over an insert.

| Beta (counter-clockwise, seen from the front) | Rod hole | Insert |
|---|---|---|
| 0° (rod points straight away from the disk center) | tail hole | the one towards the center |
| 45°, 315° | tail hole | a diagonal one |
| 90°, 270° | tail hole | a side one |
| 135°, 225° | inner hole | a diagonal one |
| 180° (rod points at the disk center) | inner hole | the one towards the center |

1. Turn the rod to the angle you want, until a rod hole sits over an insert.
2. Slide two M3 washers (9) between rod and disk, over the insert. Together they are 1 mm thick and fill the gap.
3. Screw the M3x10 (7) through the rod hole and the washers into the insert and tighten it lightly.
4. For the best repeatability, push the rod in the same direction every time while tightening.

The short lines next to the inserts mark the 45° steps; the rod's center line points at one of them.

The expected accuracy is about ±0.5°: the rod holes are 3.2 mm for a 3 mm screw, 12 mm from the hinge. This is an estimate from the dimensions, not yet measured. Use the one-piece variant when the angle must be certain.

To free the rod again, remove the locking screw and the two washers.

# 7. The one-piece part
Nothing to assemble: screw it to the motor like the disk, and turn a marker screw into the two small holes at the hinge and at the rod tip.

The angle is `beta_fixed_deg` in `Params` (30°). For another angle, change the value, press F5 and export `DiskRodFixed` again.

The rod front face is `rod_gap` + `rod_t` (6 mm) in front of the disk front face, the same offset as in the bearing variant, so the camera sees both variants in the same planes. Behind the raised rod the part is solid down to the flat back.

# 8. If something does not fit
| Symptom | Cause | Fix |
|---|---|---|
| Bearings do not go in by hand force | Printed bore too small | Raise `bearing_fit` by 0.1 mm and print the disk again, or scrape the bore lightly |
| Bearings fall out | Bore too large | Lower `bearing_fit`, or put a drop of superglue on the outer ring only |
| Rod stops quickly after a flick | Nut or collar touches the outer ring, or the nut is far too tight | Loosen the nut slightly; check that the bearing is flush with the front face |
| Rod rubs on the disk | An insert stands proud, or the bearing is not fully seated | Press the insert or bearing in further |
| Rod wobbles out of the plane | Nut too loose, or only one bearing fitted | Tighten the nut; fit both bearings |
| Insert spins or pulls out | Hole too large for this insert | Lower `insert_hole_d` |
| Rod scrapes once per turn at the back | The nut touches the edge of the 8 mm hole or the bearing shield | Center the rod while tightening; if it still rubs, put a 3 x 5 x 0.5 mm shim ring between nut and bearing |
| Disk is loose on the motor | Screws longer than 6 mm bottom out | Use M3x6 |
