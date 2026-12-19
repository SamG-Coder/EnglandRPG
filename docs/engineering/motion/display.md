# Flashes in the gaps between leaves

The [fast turn](takeover.md) ends in a hold. At pixel (1031, 349) the camera, panel, wind and shutter are all fixed for frames 170, 181 and 182. The primary ray hits a leaf each time. The displayed brightness goes dark, bright, dark. Nearby on the same column another pixel does the opposite. This fluctuation is visible even though the [geometric reveal test](recovery.md) finds no new occlusion during the hold.

## Measure what changes on screen

[Collect the 1080p native comparison](occlusion.md) with the revised board and TreeGen elder. Retain the two extra frames 181 and 182 as well as the 16 anchor poses. Then run the [display check](../../../tools/check_display_motion.py) from the project root.

~~~powershell
python -B tools/test_display_motion.py -v
python -B tools/check_display_motion.py live --root out/hd --reference refA refB --out out/hd/display.json
~~~

The checker pools 4,096 and 8,192 samples in scene-linear RGB at each endpoint. It applies +1.65 stops, Reinhard and sRGB to the mean. The live side uses the recorded 8-bit RGB output. Every saved channel must agree with an independent transform of the live linear film within 0.505 of a code. We use weights 0.2126, 0.7152 and 0.0722 on these display codes. This gives a number between 0 and 255. Physical light and energy comparisons use the separate linear measurements.

At a fixed screen pixel subtract the expected change from the displayed change. For example, a rise by 100 where the reference rises by 100 has zero residual. A change of either sign where the reference is stationary counts in full. This test covers real motion across the screen, without warping to the previous surface. Count absolute residuals strictly above 20, 40 and 80 to locate individual failures. These diagnostic levels have no perceptual calibration.

A pair belongs to the canopy sample if either primary hits the lamp, wood of the elder or a blade. The seven adjacent moving pairs start at 24, 58, 67, 77, 103, 117 and 124. The held span of eleven steps and final adjacent pair are separate. Use `--held` to test only those two comparisons. A report includes the source digests, additive totals, workgroup borders and twelve largest canopy residuals per pair.

## Before the extra gap checks

v147, RTX 5080, 1920 × 1080, one jittered camera sample, 16 primary and eight secondary light samples, coverage setting 4, temporal reconstruction. Each comparison has the same light, lens and pose as its reference.

| Pair | Canopy observations | Mean absolute | RMS | Over 20 | Over 40 | Over 80 |
|---|---:|---:|---:|---:|---:|---:|
| Seven moving pairs | 1,465,745 | 4.723 | 9.232 | 58,821 | 10,280 | 1,845 |
| 170 to 181 | 198,874 | 3.657 | 7.553 | 4,692 | 803 | 189 |
| 181 to 182 | 199,027 | 2.467 | 6.246 | 2,638 | 678 | 197 |

| Pixel from upper left | 170 | 181 | 182 | Pooled reference for all three |
|---|---:|---:|---:|---:|
| (1031, 349) | 81.019 | 243.860 | 84.520 | 243.332 |
| (1031, 402) | 244.932 | 81.373 | 244.932 | 245.915 |

At (1540, 156) during movement, the expected change from 58 to 59 is 121.1 to 238.3. The live result falls from 128.0 to 65.6. The reference noise and coverage of a moving silhouette both matter in this comparison. The two held examples have identical reference frames and remove that ambiguity.

The first 16 positions in the adaptive leaf pattern can all miss the rectangle. A nearby primary can switch this pixel between 16 probes and a longer search. In the two held examples the second 16 positions include two direct lamp hits each. A useful correction must measure visibility from within this same pixel and must preserve the radiance of its own shaded foreground.
