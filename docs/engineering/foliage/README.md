# V01 · Can a blade or a gap vanish during a step?

**Phase 2B diagnostic · 19 December 2026.** This uses the retained [Black Elder](../elder/README.md) straight from TreeGen Studio. One real emitting rectangle shines through the [wind-driven crown](../acceleration.md). The striking black and white contrast isolates small changes in visibility. The plant remains rejected for production.

The revised backlit pass preserves every feature at the stated 30% threshold. The [front-lit control](front.md) still reveals severe error on small leaves against the grey sweep. The [1100 × 900 follow-up](native-front.md) measures the leaves and bark separately on both sides of their boundary. A [directional power check](bark-light.md) tests what happens to the light at a single tilted surface. A good result against the lamp cannot sign off the plant.

| Start | Reversal | Return |
|---|---|---|
| ![First view through the crown](light-0.png) | ![At the end of the sidestep](light-54.png) | ![At the start of the hold](light-108.png) |

Direct native frame bytes from the revised test. The small film is deliberate.

## Experiment

The [walk](../../../tools/check_foliage.py) takes the eye 1.499 m sideways and back at 1.60 m height. The camera aims higher as it crosses the crown. Travel reverses at frame 54. The emitter moves and changes power on a different phase. Wind advances from 0 to 3.6 seconds. From frame 108 through frame 119 everything holds still while the camera sample sequence continues. There are no cuts. A ray through every film corner falls inside the front of the light with at least 18.84% of its half extent to spare. Every primary hit was on a leaf, bark or the emitter.

Use 192 × 108 for deliberately small features, horizontal field of view 18.5°, exposure −3.25 EV for display only, one fresh camera path, one explicit light sample per diffuse or glossy vertex and a 12-vertex cap. Native Vulkan ray queries on RTX 5080, driver 2584739840, synchronization validation enabled. Record 120 frames with seed 1. Freeze **each** pose for two 256-sample references at seeds 37001 and 79001. The camera, emitter, wind and lens are matched at every frame. The reference films also agree on geometry counts. A later control compares exact raw input and guide bytes.

Divide scene-linear luminance by the current source luminance. A value of 1 represents an unobstructed light. A shaded blade contributes a little of its own radiance. These values approximate open area in this view. The mean absolute gap between this measurement and its normalized second-moment counterpart is 0.052 percentage points. The two independent mean films differ by 0.610 percentage points on average. The [geometric check](#geometry-check) below measures actual open area separately.

## Lost features

Count a missing dark feature if both references fall below 70% of the light and the reconstruction exceeds 99.5%. Count a missing bright gap if both references exceed 30% and the result falls below 1%. These thresholds isolate severe losses in this experiment. A pixel can be partial in both masks. Across the 2,488,320 observations, 2,140,141 have at least that much darkness and 503,094 at least that much light. A second check isolates a tiny dark feature with all four neighbours above 85%, or a bright one with all four below 15%, using their average reference.

| Variant | Lost dark | Lost bright | Isolated dark of 160 | Isolated bright of 3,856 | Entire film MAE | Partial MAE | Coverage queries per pixel |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw input | 115,262 | 95,775 | 98 | 2,231 | 6.694% | 37.622% | — |
| Original edge test | 934 | 2,656 | 17 | 585 | 0.896% | 4.093% | 21.85 |
| Projected light and 32 probes on backlit foliage | 0 | 0 | 0 | 0 | 0.626% | 2.784% | 30.96 |
| Early stop after 8 probes | 19 | 15 | 0 | 2 | 0.818% | 3.320% | 13.11 |
| Early stop after 16 probes | 0 | 0 | 0 | 0 | 0.670% | 2.816% | 19.50 |
| Revised pattern and mixed neighbourhood check | 0 | 0 | 0 | 0 | 0.625% | 2.737% | 21.82 |

MAE is mean absolute error expressed as a fraction of panel luminance. The partial mask contains all 389,913 observations between 10% and 90% on the average reference. The original test used 64 probes near a visible source and two diagonal probes at other leaf edges. Among the 934 dark losses, 274 had nine primary hits on the source in their 3 × 3 neighbourhood. Every lost bright gap had no primary hit on the source in its 3 × 3 neighbourhood. Even the denser strategy loses weaker features. At 10% contrast the original lost **22,527** observations, the dense intermediate test **85**, and the 16-probe early stop **1,051**. The checker reports a sweep down to 5%.

The revised pattern gives 33 dark losses and 157 bright losses at 10% contrast, 6 and 2 at 20%, 1 and 0 at 25%, then none at 30%. The [measurements](evidence.json) retain the weaker thresholds. The input check confirmed identical raw paths and geometric guides for the original and revised runs.

## Flicker and lag

Measure the absolute change in the error at a fixed screen pixel after subtracting the corresponding reference change. Require partial coverage on at least one side of each pair. This yields 261,777 outward pairs, 280,716 returning pairs and 29,722 pairs during the hold. Even a perfect reconstruction has finite error against these noisy references. The two reference streams use the same subsequences as themselves on consecutive poses. During the hold their films repeat exactly.

| Variant | Out | Return | Hold | Pixels over 25 percentage points of error |
|---|---:|---:|---:|---:|
| Original edge test | 4.923% | 4.977% | 3.089% | 15,519 |
| Projected light and 32 probes | 3.225% | 3.240% | 0.053% | 6 |
| Early stop after 8 | 4.080% | 4.076% | 0.204% | 229 |
| Early stop after 16 | 3.330% | 3.343% | 0.061% | 9 |
| Revised pattern and mixed neighbourhood check | 3.196% | 3.191% | 0.056% | 4 |

For 137,942 transitions larger than half the lamp, fit the current residual to the previous minus the current reference by least squares. The projected 32-probe result retains a fitted +0.140% of the old signal. The 16-probe stop gives −0.090%. This signed projection can cancel opposite errors and includes reference noise and edge spread. Check the counts and individual witnesses alongside it.

## Probe placement

The original 32-point lattice used row `(13k+8) mod 32` for column k. A narrow oblique branch could fit between parallel lines of samples. For a candidate direction, project every point and the unit pixel onto the normal. The area of the pixel up to any position on this line is the cumulative distribution of the sum of two uniform variables, one per axis, scaled by the two absolute components of the normal. The maximum gap between sorted cumulative areas measures the largest parallel strip containing no probe in that direction. Include the intervals at both ends.

Search over row permutations by swapping pairs. Penalize large gaps and the root-mean-square difference between the sorted cumulative areas and the uniform quantiles, considering both the first 16 and all 32 points. No tree geometry or image enters this search. The [numerical check](../../../tools/check_foliage_rays.py) evaluates the retained pattern over 1,440 directions. The largest empty strip **found** shrinks from 30.47% of a pixel to 21.53% for the prefix, and from 19.91% to 13.30% for the full set. A curved or perforated leaf can still dodge the samples.

Testing the first 16 probes against only the central primary caused a separate failure at (2, 68) during the hold. The two references average .724. On ten frames the centre and all early probes saw light. The reconstruction was 1.0. On the other two frames the centre saw a leaf and prompted additional samples. The result dropped to about .78. Requiring the extended set when the surrounding primaries include both lamp and foreground keeps this pixel close to .78 throughout the hold. This improves stability with a remaining area error.

## Geometry check

The [independent CPU picker](../../../tools/check_foliage_rays.py) reads the original TGE1 positions, indices and leaf alpha at time zero. It culls candidate bounds in projection, solves each ray and triangle in double precision, filters four image taps, applies the 0.43 cutoff and selects the nearest surviving hit. At the first actual camera offset, (¼, ⅔), all 20,736 primary surface classes match Vulkan. All matched bark and leaf ranges agree within 1 mm. This comparison covers only the rest pose.

The following pixels were selected **after** finding failures on the first run. Coordinates start at the upper left. The two grid columns show the actual open fraction from 4,096 and 16,384 deterministic visibility tests within one pixel. The renderer columns show normalized radiance including light scattered by the foliage.

| X, Y | Open, 64² | Open, 128² | Original | Early stop after 16 | Revised |
|---|---:|---:|---:|---:|---:|
| 25, 24 | .3618 | .3622 | 1.0000 | .3750 | .3438 |
| 109, 49 | .4912 | .4899 | .0010 | .5002 | .4692 |
| 2, 83 | .5222 | .5232 | .0005 | .5004 | .4691 |
| 55, 94 | .4409 | .4413 | .0001 | .4376 | .4688 |
| 63, 46 | .4219 | .4229 | .0010 | .4379 | .4068 |
| 61, 44 | .3918 | .3925 | .0008 | .3129 | .3753 |

At (25, 24) a narrow branch covers 63.78% of the footprint. The surrounding primaries saw the lamp and two leaves. None saw bark. The old search returned the central lamp colour even for exact branch hits. At (109, 49) all nine primaries were leaves with less than 3.5% relative range spread. Both diagonal coverage rays would have found light, but the old edge test scheduled neither. At (55, 94) both diagonals actually miss the gap. More than one change is required.

## When the neighbourhood has no suitable colour

The [support diagnostic](../../../tools/check_foliage_support.py) repeats a 7 × 7 search with the intermediate projected-light probe pattern. At the default tree eye, 87 of 19,520 probes had no matching surface class. Of those, 64 hit bark and 23 hit the grey studio sweep. Using black at those positions caused a significant deficit. Across the 22 pixels with absent sweep support, the rendered mean was .00667 against .02842 in the 8,192-sample native control. At the backlit walk start 779 of 646,124 probes had no support, all on bark.

The script also aims a 1° pinhole camera at selected missing samples. It confirms the centre hit in a separate observation and measures the middle pixel of a 1,025 × 1 strip at 1,024 samples. At the default eye, (77, 3) had no sweep representative although both original probes reached it. The first subray at (¼, ¼) measures .21719 scene-linear luminance. The whole pixel measures .06047 in the reference. The interim black fallback gave zero. Assigning the bright value to the whole pixel would overstate it. The backlit bark witnesses are much dimmer, .00016 to .00269.

With extra coverage probes and one material sample for the missing region, the revised result at (77, 3) is .05157. The sample receives direct lighting from actual visibility tests. Over those 22 sweep pixels, mean absolute error falls from .02655 to .01224, and over 64 bark pixels from .03216 to .01936. On 299 affected backlit pixels it rises slightly from .07196 to .07382. The fallback retains only one representative of the unsupported region and omits its indirect lighting. This is a preview approximation.

## Native ray counts

One fresh 1920 × 1080 observation per pose with all detail retained. Path and shadow counts match across the original and dense controls. Additional visibility here is substantial, particularly while looking through the canopy at the light. These are counts only.

| Camera | Primary and continued path segments | Shadows | Original coverage | Projected light and 32 probes | Revised coverage, including fallback shadows |
|---|---:|---:|---:|---:|---:|
| Default tree | 5,384,274 | 3,445,510 | 1,012,720 | 1,012,720 | 1,041,408 |
| Near leaf spray | 5,509,081 | 4,003,773 | 1,065,156 | 1,065,156 | 1,072,030 |
| Walk start | 5,445,292 | 3,768,893 | 9,003,110 | 60,960,248 | 34,699,767 |
| Reversal | 5,250,680 | 3,514,839 | 11,751,780 | 60,623,816 | 35,886,978 |

## Repeat

Run from the project root with a release Vulkan binary, Python and NumPy. The first command needs new capture directories. Use a new label for another build and omit `--references` to keep both reference streams. The optional `--strict` check rejects either type of loss at the 30% diagnostic level. Use `--control LABEL` to compare the input observations before assessing a filter change. The final command needs a new folder and also runs the higher-resolution ray counts.

~~~powershell
python tools/check_foliage.py walk --exe $exe --references
python tools/check_foliage_rays.py walk
python tools/check_foliage_support.py out/foliage/support --exe $exe
~~~

The first checker writes `silhouette.json` next to each sequence, the second `rays.json`. The last writes `support.json` under its output folder. Full binary films remain local. None of these controls establishes forest performance, validates a sky model or grants asset approval.
