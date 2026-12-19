# Walking past the upright

**Phase 2B diagnostic.** On the v49 build the bright gap behind the upright recovered to 0.38% luminance error four frames after exposure. The shaded interior still measured **27.78%** on the selected poses, above the [10% target](../../production/plan.md). Two thirds of that error came from the TreeGen elder.

## Replay

The [checker](../../../tools/check_takeover.py) models the [viewer](../../../src/viewer.rs) at 60 Hz for 183 uncut frames. It drives the renderer with poses, so input delivery and presentation need separate testing. The [guided walk](walk.md) supplies the first 25 poses, lamp, hinge and wind. The same nine-point floor support sets eye height to 1.60 m. The eye travels 2.366 m horizontally, with at least 247.7 mm clearance including the swept shutter.

| Frames, zero based | Action |
|---|---|
| 0–24 | Follow the tour to the handover pose. |
| 25–70 | Hold A at 1.25 m/s. The foreground upright crosses the opening. |
| 71–110 | Turn 46° right and pitch up 18°, hold briefly and return. Peak yaw speed reaches 239.6°/s. One wheel step changes horizontal FOV from 62° to 54.56° on frame 78 and back on 104. |
| 111–170 | Hold D for seven steps, reverse to A for seven and return with D to the exact eye, aim and lens of frame 24. |
| 171–182 | Hold the view and pause all three animation channels at frame 170. Continue independent live samples. |

The live film supplies hit records on **every** frame. Independent references cover frames 24, 25, 58, 59, 67, 68, 77, 78, 88, 103, 104, 117, 118, 124, 125 and 170. The final reference also serves the twelve identical holds. Only the first 15 selected frames contribute to moving totals. This sparse check leaves the roadmap's full matched sequence and visual review outstanding.

## What the error measures

Follow the [visibility tracks](measurement.md) through intervening frames. Mark an upright reveal only when the previous observed hit was the upright, then propagate that mark along the same depth-checked links. Across the run the upright occupied at least 3,310 primary pixels. There were 3,877 observed upright-to-emitter reveals.

Every percentage below uses summed absolute scene-linear luminance difference divided by summed reference luminance with a floor of 0.01 per pixel. Bias preserves the sign of live minus reference. The centre covers the middle half of both dimensions. The residual compares consecutive selected frames, subtracting the preceding error at the motion-compensated location on matching shaded interiors.

An **interior** hit requires a non-emitter surface and reference channels below 1. Its four direct neighbours must pass the same test and share its tag. This admits bark, leaves, corners and gaps within one assembly. A direct hit on the bright backdrop is excluded. A subpixel glimpse of it can still influence the integrated reference.

| Four frames after reveal | Observations | Error | Bias |
|---|---:|---:|---:|
| All hits | 5,813 | 0.89% | +0.00% |
| Upright to emitter | 194 | 0.38% | +0.06% |
| Upright to shaded interior | 1,954 | 25.08% | −5.16% |
| All shaded interiors | 3,009 | 27.78% | −0.75% |
| Room interiors | 2,709 | 14.38% | +2.10% |
| Elder interiors | 300 | 53.39% | −6.21% |

The emitter carries 98.5% of the all-hit denominator. The moving centre measured 2.63%, shaded interior 10.54% and residual 11.04%. At rest the whole shaded interior measured 13.02%, 13.40% and 13.56% at offsets 0, 4 and 12. The frozen view continues to show error. Age zero and age four can include different observations as tracks disappear and new ones enter.

## Where to inspect

Of the 3,009 observations, 254 bark hits account for 54.50% of absolute error, 46 leaves for 11.52%, 885 opening timbers for 21.88% and 444 working board hits for 6.51%. Effective history is below two on 145 bark hits. At frame 67 a tracked bark sample stays near 5.29 m but crosses a large normal change. Increasing history across such changes risks borrowing from a different surface.

No shutter hit occurs in this age-four interior mask. Within four horizontal or vertical pixel steps of a shutter hit there are 79 opening timbers, 25 walls, three leaves and one bark hit. Of the 79 timber observations, 42 have a normal dot product below 0.85 with a direct neighbour. Those 42 measure 181.77% error against 7.41% for the other 37. At frame 103, row 87, the opening turns a right angle between columns 254 and 255. The shutter starts at column 257. Check subpixel coverage at this junction separately from noisy bark.

| Frame | Pixel from upper left | Surface | Live Y | Reference Y | Reference SE | History |
|---:|---|---|---:|---:|---:|---:|
| 58 | 202, 173 | Working board | 0.0499 | 0.0241 | 0.00073 | 4.15 |
| 67 | 237, 92 | Bark | 0.5517 | 0.1113 | 0.00344 | 1.00 |
| 103 | 255, 87 | Opening | 0.1150 | 0.0143 | 0.00051 | 15.55 |
| 117 | 265, 100 | Opening | 0.0054 | 0.1144 | 0.00377 | 3.27 |
| 124 | 255, 68 | Leaf | 0.0861 | 0.7162 | 0.04940 | 2.00 |

## Reference uncertainty

Reference A at 2,048 paths measured 28.41% age-four interior error on 3,009 observations. B at 8,192 measured 27.82% on 3,007. The reference threshold slightly changes membership. Pool the first and second moments weighted by path count before applying the mask. For each pixel estimate the standard error of the reference mean with `sqrt(max(0, mean(Y²) − mean(Y)²) / (N − 1))`. Summing these estimates with the same luminance denominator gives 2.77% at 10,240 paths. Observations differing by more than three estimated standard errors account for 95.21% of the absolute error. These describe reference noise only. Rare light paths may be missed and the same reference seeds recur across poses.

The sample-grid score includes changes in the location of camera samples. See the [fixed-centre occlusion check](occlusion.md) for same-part occluders, individual trajectories and a stationary negative control.

## Repeat

Use the [prepared room](../grain/README.md), V01, Python and NumPy. The v49 run used an RTX 5080, driver 2584739840, Vulkan validation, 320 × 180, depth 12 and no warmup. The executable SHA-256 was `D7FA7866F0EA2D4A374FC25603C8063B894A37C0B6DC94F0328E20978E781A45`. Each live frame used one path, starting at seed 1, with 16 primary and 8 secondary light samples and coverage 4. Both unfiltered references used one light sample per vertex.

Run from the project root with fresh output names. The first command writes only JSON. The second records and grades with A. The remaining commands add B and grade the pooled film, then reuse both references on another live build.

~~~powershell
$exe = 'out/EnglandRPG.exe'
$d = 'out/takeover/baseline'
python tools/check_takeover.py out/takeover/plan --plan
python tools/check_takeover.py $d --run $exe --adapter NVIDIA --spp 2048
& $exe out/grain/grain.json --elder fixtures/elder/V01.treegen --width 320 --height 180 --validate --micromap auto --depth 12 --exposure 1.65 --reinhard --adapter NVIDIA --sequence "$d/referenceB" --route "$d/reference.json" --record reference --seed 530000 --samples 8192 --batch 8
python tools/check_takeover.py $d --grade --reference "$d/referenceB"
python tools/check_takeover.py $d --grade --reference "$d/reference" --also "$d/referenceB"
python tools/check_takeover.py out/takeover/candidate --run out/candidate.exe --adapter NVIDIA --reference "$d/reference" --also "$d/referenceB"
~~~

`--grade` reads existing films on CPU. The default run writes `scores.json`. An explicit reference produces `scores-<directory>.json` and pooling writes `scores-pooled.json`. Keep scene and tree files unchanged across comparisons. The checker compares reported scene paths, topology counts, poses, light and seed ranges. The reports contain no mesh or texture digests.
