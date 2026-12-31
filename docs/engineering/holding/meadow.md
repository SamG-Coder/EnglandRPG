# Wind across Wharram Percy

Grass and herbs move in the same world-space breeze on both sides of a track. A seed head on a long stem travels farther than a grazed blade or the fleshy leaves at the pond. These differences in flexibility are artistic choices. The [evidence for vegetation at the pond](banks.md) concerns plant remains and habitat.

## What moves

The [native selection](../../../src/accel/meadow.rs) assigns maximum lateral travel by mesh name. The units are metres of horizontal travel per metre of local height. Selection requires a static prototype in the patch table and a two-digit variant. The independent, directly placed shoots and the original pond margin have world coordinates, so the same transform would put their pivot in the wrong place. They stay fixed. Loose chalk and the straw at the sill also stay fixed. A new prototype stays rigid until reviewed.

Each [placement](../../../src/site.rs) supplies a translation, a heading, a uniform scale `s` and the fitted gradients `gx`, `gy` in world coordinates. For a dimensionless horizontal drift vector `w`, only the instance matrix's local Z column changes.

~~~text
C = s * (w.x, w.y, 1 + gx*w.x + gy*w.y, 0)
~~~

The planting plane at local Z zero stays fixed. At height `h` the displacement is `s*h*w` in plan and the dot product of that displacement with the gradient vertically. A buried root therefore moves slightly in the opposite direction. The shear preserves the determinant of the original transform. Stems, leaves and fruit already attached in a template remain attached. Uneven soil still requires a check because a tip can cross several triangles with different slopes.

## Reproduce the envelope check

Run [holding_meadow_check.py](../../../tools/blender/holding_meadow_check.py) from the project root against a full packed village with the common oven, E1, the rick, North Manor and the bank layer.

~~~powershell
& D:/BlenderCLR/install/blender.exe tools/blender/holding_meadow_check.py --scene out/holding_world/village27.json
~~~

The check reads the Rust compliance match arms and compares the set of names with the actual export. It requires unique static mesh parts and uses the corresponding indexed vertices in the sibling `.bin`. Every moving mesh is stressed by **nine per cent more than its own value**, measured as the length of the full vector. The bound covers all directions and all smaller magnitudes.

* Adjacent duplicate vertices introduced at UV seams collapse back to the original sections. Each section is a contiguous grid in authored order. The lowest vertex of each section starting at least 1 mm below local zero is its root witness. The highest vertex of every section is its crown witness. A zero-tolerance triangle intersection test links secondary sections to rooted ones through the mesh.
* The terrain index has to match the packed inner vertex coordinates in plan and every triangle in order. The elevations come directly from that export. Where a fan connects two resolutions, the largest difference between its stored centre height and the interpolated diagonal is subtracted from the margin.
* Each half-metre bin records the extreme X and Y slopes of all triangles in a 125 mm collar around it. The check rejects any sweep exceeding that collar. If `r` is that stress times `s * abs(h)`, the largest possible loss of clearance along any such displacement is bounded by `r` times the largest slope difference from the fitted gradient. Taking the two component extremes independently makes the estimate conservative even across triangle boundaries. Bank crowns are also checked against the water level.
* The whole swept mesh fits in a cylinder whose horizontal radius is the largest `s * (length(vertex.xy) + stress * abs(vertex.z))` in the template. The check compares these cylinders against every supplied barrier, the mapped way widths, work areas and openings. It also tests the bank layer against the approach to the water and the nine view segments used in the [bank check](../../../tools/blender/holding_banks_check.py).

The check requires 2 mm of burial, exposure and clearance from occupied ground. A failure means the test cannot certify the placement at that amplitude. Inspect the local triangles before deciding whether the plant needs moving. Each rooted part must retain a point in soil and every section must retain a point above it. Leaf overlap with neighbouring plants and partial burial of a blade are expected.

The three kinds of the chalk grassland stand right on the ground and have no root below it. The check cannot judge them and says so.

On 31 December 2026 the six kinds of the bank turf and the dale were checked one by one, placement by placement, on the packed village of that day. All 1,896 keep their roots in the soil by at least 6.9 mm. They stood still in the wind until then.

## Packed village27 measurements

All 36 selected mesh types matched. The scene contains 56,612 moving placements and 1,422 rigid ones in the patch table. The test checked 17,179,562 root witnesses and 17,793,101 crown witnesses. The following conservative lower bounds are rounded to micrometre precision.

| Layer | Moving meshes | Placements | Burial, mm | Exposed height, mm |
| --- | ---: | ---: | ---: | ---: |
| Fields | 12 | 8,000 | 8.993 | 8.577 |
| Wayside | 32 | 18,738 | 4.674 | 7.495 |
| Eaves | 12 | 414 | 26.113 | 19.726 |
| Grazing | 17 | 3,360 | 5.868 | 4.421 |
| Pasture | 23 | 22,000 | 4.238 | 2.885 |
| Banks | 18 | 4,100 | 5.151 | 7.363 |

Every bank crown retained at least 7.54 mm above the water. The nearest swept edge cleared the 2,640 barriers by 10.66 mm and the protected tread widths by 4.63 mm. The smallest margin across all work and passage reservations was 3.51 mm. The nine water views stayed open.

The check uses placement coefficients rounded to native single precision and evaluates the bounds in double precision. Its scope is the packed geometry and the stated transform. Actual animation matrices, frame history and visual quality require a separate native run.

## Native motion

[The GPU pass](../../../shaders/breeze.comp) follows a broad gust with two smaller ripples. The along-wind direction is shared with the trees. A placement-specific phase varies the shortest oscillation. The [species table](../../../src/accel/meadow.rs) limits the shear for each plant type, with smaller excursions for stubble and heavy dock. Only grounded templates move. The root plane stays fixed and the shear follows its slope. Each clump bends as one unit, including flowers attached to its stalks. It has no independent blade collisions or fluid simulation.

The same displacement writes the ray-query instance and the motion history before the acceleration structure update. All paths see the updated triangles, including shadow and reflection queries outside the current view. The CPU updates only the initial rigid records when a gate or trough moves. On the first held frame the motion history catches up without another acceleration structure build.

With `ENGLANDRPG_SITE` set to the prepared full village, `cargo test --release --locked check_village_daylight -- --ignored --nocapture` also runs the [wind readback](../../../src/renderer/breeze_test.rs). On village27, RTX 5080, 960 × 540 DLSS 4.5 Quality, the 1.26-second gust moved all 56,612 eligible patches. The bank view had 43,304 primary samples on these patches and 1,397 had a motion component larger than one input pixel. Tests checked the instance matrix against the matching motion record, every BLAS address and mask, fitted slopes, rigid changes during a hold and while moving, bitwise return to rest and repeatability. Vulkan synchronization validation reported no errors.
