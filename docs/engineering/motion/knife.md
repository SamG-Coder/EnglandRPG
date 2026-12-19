# Shadow below the knife

On [film frame 16](walk-16.png) a thin bright strip is visible below part of the blade. The [seated study](../grain/seating.md) has two relevant effects. The steel is physically above the board. The reconstruction can also brighten an area on the board where most paths to the panel are blocked.

## Separate shape from light

The shortest measured separation between blade and board is 2.210 mm. The corresponding separation at the haft is 0.067 mm. Projecting the blade segment onto frames 16, 302 and 533 at 1920 × 1080 gives 1.707, 2.377 and 1.561 pixels. Of 65 interior points on that segment, 65, zero and 58 respectively had a clear line to the eye. Projection alone overstates the gap visible on frame 302. The closest approach of the haft was hidden on all three views. These measurements describe the test mesh. The knife's mass distribution and resistance to rolling remain unverified.

The [shadow check](../../../tools/check_knife_shadow.py) first finds the lower outline of the visible knife on each vertical pixel centreline in eighth-pixel steps. The first row below that outline is row zero. A point enters the score only if an independent 8 × 8 grid of camera probes sees the board, and the recorded jittered hit agrees with the CPU on part number and range within 0.05 mm. This excludes much of the mixed silhouette. The blade and haft have different triangle ranges. The test makes no selection by brightness.

On the [fast turn](takeover.md), v147 frame 68, pixel (1233, 970) lies three rows below the blade. The reconstructed luminance is 0.02613. The 12,288-sample estimate is 0.00419 with standard error 0.00020. The display shows 77.1 against 29.4 on a scale of 0–255. At a similar distance below the haft, (1396, 997) shows 44.3 against 15.2.

## Initial measurement

v147 on the RTX 5080, native 1920 × 1080 with the elder and moving panel, 16 primary and eight secondary light connections, coverage 4. The 11 poses are 24, 25, 58, 59, 67, 68, 117, 118, 124, 125 and 170. Each linear change uses the sum of per-pixel reference luminance floored at 0.01 as denominator. Display error is the mean absolute difference after the [display transform](display.md). The last two columns count individual excursions beyond 20 codes.

| Region | Observations | Linear absolute | Bias | Reference SE | Display error | Bright | Dark |
|---|---:|---:|---:|---:|---:|---:|---:|
| Blade, rows 0–1 | 1,746 | 10.19% | −4.37% | 2.16% | 4.36 | 31 | 7 |
| Haft, rows 0–1 | 1,862 | 6.91% | −0.45% | 1.61% | 2.99 | 7 | 0 |
| Blade, rows 2–7 | 5,650 | 28.82% | +15.64% | 1.73% | 14.41 | 1,652 | 0 |
| Haft, rows 2–7 | 6,020 | 9.25% | +6.17% | 1.31% | 5.22 | 171 | 0 |
| Both, rows 8–15 | 15,568 | 5.69% | −2.29% | 2.05% | 2.64 | 14 | 0 |
| Both, rows 16–33 | 35,028 | 3.25% | −0.82% | 1.88% | 1.40 | 0 | 0 |

A thin object close to parallel with its support can cast a shadow past the second row. Its visible upper surface may even be farther from the eye than the receiving point. The old contact rule looked only two pixels away, required a closer surface and rejected similar normals. Check the shadow against real intersections on both sides of the blade. Darkening the whole strip would erase some of the visible gap.

## Reproduce

Use the [1080p fast-turn recordings](occlusion.md). For a film check, first collect the five [close views of the fruit](seams.md), including the knife in the same frames. Give the local directory of the verified Embree library on the first use of each cache.

~~~powershell
$lib = 'D:\BlenderCLR\install\blender.shared'
python -B tools/test_knife_shadow.py -v
python -B tools/check_knife_shadow.py live --root out/hd --embree $lib --cache out/hd/knife.npz --out out/hd/knife.json
~~~

For a later analysis, give its name in place of `live`. The checker validates the camera, room mesh, seed and primary hit digests on reuse. Supply two matching reference recordings with `--reference` if their names differ from `refA` and `refB`. Use `--walk` with a separate cache for the five film poses. A new surface response requires new references even if geometry is unchanged.
