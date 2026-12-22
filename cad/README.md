# CAD: first test rig
Parametric FreeCAD model (made with FreeCAD 0.21) of a small 3D-printed disk and rod for the iPower GM4108H with encoder.
Viewing, printing and assembly are described step by step in the [guide](GUIDE.md).

![Assembly](images/assembly.png)

One disk and one rod cover two tests:

- **Fixed rod** (camera evaluation with a known beta): add the index screw. The rod then locks every 45°.
- **Free rod**: leave the index screw out. The rod turns on the bearings.

A third, one-piece part gives a ground truth without any play:

- **`DiskRodFixed`**: disk and rod printed as one part, with the rod at `beta_fixed_deg` (30°).
  The rod lies in the plane of the disk front face. It is hidden in the model; show it with the space bar.

![One-piece variant](images/disk_rod_fixed.png)

## Files
```text
test_rig.FCStd      the model; all dimensions are in the spreadsheet "Params"
print/*.stl         parts in print orientation, exported from the model
images/*.png        pictures for this page and the guide
GUIDE.md            how to view, print and assemble the three variants
```

## Changing the model
Open `test_rig.FCStd`, double-click **Params**, change a value and recompute (F5).
Every sketch dimension refers to a named parameter, so nothing has to be edited in the sketches.
`alpha_deg` and `beta_deg` only turn the disk and the rod in the view.
Export the STL files again after a change (select a body, File > Export).

The frame matches the URDF of the Isaac Lab simulation (`isaac/src/sbal_isaac/make_urdf.py` on `dev/isaaclab_sim`):
origin at the disk center, X towards the viewer, Y right, Z up, hinge at the top and rod pointing up at zero.

## Parts
| Body | Print with | Notes |
|---|---|---|
| `Disk` | marked front face on the bed | No supports. Bearing bore, screw heads and inserts are all reached from the front. |
| `Rod` | marked front face on the bed | No supports. The two small bosses on the back keep it 1 mm off the disk. |
| `DiskRodFixed` | marked front face on the bed | No supports. Pilot holes at hinge and tip take the marker screws. |
| `MotorBracket` | foot plate on the bed | No supports. Screw or clamp it at the table edge, so the rod can swing below the table top. |

`Motor_GM4108H_ref` and `Bearings_623ZZ_ref` are placeholders and are not printed.

## Hardware
| Use | Part |
|---|---|
| Disk to motor (rotor side, bolt circle 30 mm) | 4x M3x6 cylinder head. The thread is only 3 mm deep: do not use longer screws. |
| Bracket to motor (encoder side, bolt circle 26 mm) | 4x M3x8 |
| Hinge | 2x bearing 623ZZ (3x10x4), M3x20 through rod and bearings, M3 lock nut on the back |
| Index (fixed rod) | 8x M3 heat-set insert in the disk, 1x M3x10 |
| Tip marker (and hinge marker of `DiskRodFixed`) | sheet-metal screw 2.9 mm |

## Before printing the disk
- Measure the heat-set inserts and set `insert_hole_d` and `insert_hole_h`.
- Printed holes come out slightly small. If the bearings do not press in by hand, raise `bearing_fit` by 0.1 mm.
- The disk is not balanced yet; the hinge side is heavier. This does not matter for the fixed-rod camera test.
