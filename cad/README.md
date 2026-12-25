# CAD: first test rig
Parametric FreeCAD model (made with FreeCAD 0.21) of a small 3D-printed disk and rod for the iPower GM4108H with encoder.
Viewing, printing and assembly are described step by step in the [guide](GUIDE.md). What to print, what to buy and what to check first is in the [parts list](BOM.md).

![Assembly](images/assembly.png)

There are two variants:

- **Bearing variant** (`Disk` + `Rod`): the rod turns freely on two ball bearings. One extra screw locks it every 45° for camera tests with a known beta.
- **One-piece variant** (`DiskRodFixed`): disk and rod printed as one part, with the rod at `beta_fixed_deg` (30°), as a ground truth without any play. It is hidden in the model; show it with the space bar.

![One-piece variant](images/disk_rod_fixed.png)

## Files
```text
test_rig.FCStd      the model; all dimensions are in the spreadsheet "Params"
print/*.stl         parts in print orientation, exported from the model; print fit_test.stl first
export_urdf.py      writes urdf/ from the model: freecadcmd cad/export_urdf.py
urdf/disk_rod.urdf  bearing variant for the Isaac Lab simulation, with meshes (OBJ) in urdf/meshes/
images/*.png        pictures for this page and the guide
GUIDE.md            how to view, print and assemble the two variants
BOM.md              parts list and the checks to do before printing
test_rig_guide.pdf  parts list and guide as one PDF, for printing
```

## Changing the model
Open `test_rig.FCStd`, double-click **Params**, change a value and recompute (F5).
Every sketch dimension refers to a named parameter, so nothing has to be edited in the sketches.
`alpha_deg` and `beta_deg` only turn the disk and the rod in the view.
Export the STL files again after a change (select a body, File > Export).

The frame matches the URDF of the Isaac Lab simulation (`isaac/src/sbal_isaac/make_urdf.py` on `dev/isaaclab_sim`):
origin at the disk center, X towards the viewer, Y right, Z up, hinge at the top and rod pointing up at zero.

## URDF
`urdf/disk_rod.urdf` holds geometry, mass and inertia of the bearing variant, with the link and joint names the simulation expects.
The masses are **estimates**: CAD volume times the density of PLA times a fill factor, plus typical hardware masses.
After printing, weigh disk and rod, enter the values in `MEASURED_MASS` at the top of `export_urdf.py` and run it again.

## Parts
| Body | Print with | Notes |
|---|---|---|
| `Disk` | marked front face on the bed | No supports. Bearing bore, screw heads and inserts are all reached from the front. |
| `Rod` | marked front face on the bed | No supports. The collar on the back keeps it 1 mm off the disk. |
| `DiskRodFixed` | flat back on the bed | No supports. The rod front stands 6 mm above the disk front, as in the bearing variant. Pilot holes at hinge and tip take the marker screws. |
| `MotorBracket` | foot plate on the bed | No supports. Clamp or screw it at the table edge, so the rod can swing below the table top. |

`Motor_GM4108H_ref` and `Bearings_623ZZ_ref` are placeholders and are not printed.

## Hardware
| Use | Part |
|---|---|
| Disk to motor (rotor side, bolt circle 30 mm) | 4x M3x6 cylinder head. The thread is only 3 mm deep: do not use longer screws. |
| Bracket to motor (encoder side, bolt circle 26 mm) | 4x M3x8 |
| Hinge | 2x bearing 623ZZ (3x10x4), M3x20 through rod and bearings, M3 lock nut on the back |
| Locking the rod | 5x M3 heat-set insert in the disk, 1x M3x10, 2x M3 washer 0.5 mm thick |
| Tip weight and tip marker of `Rod` | M5x16 with 2 nuts M5, turned into the 4.5 mm hole from the front, flush at the back |
| Tip and hinge marker of `DiskRodFixed` | sheet-metal screw 2.9 mm |

## Before printing the disk
- Check the heat-set inserts: the holes fit the standard M3 insert (4.6 mm outside, 5.7 mm long). For another size set `insert_hole_d` and `insert_hole_h`.
- Printed holes come out slightly small. If the bearings do not press in by hand, raise `bearing_fit` by 0.1 mm.
- The disk is not balanced yet; the hinge side is heavier. This does not matter for the fixed-rod camera test.
