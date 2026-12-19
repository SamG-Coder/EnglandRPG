# Eye-height walk past the elder

**Phase 2B · foliage shading remains open.** Strong backlighting makes a lost shape obvious. The [panel test](README.md) can miss wrong shading when both the leaf and the branch behind it look dark. This second pass looks into the lit side of the crown against the grey studio sweep. It uses the same unmodified [TreeGen V01 specimen](../elder/README.md). The three views below come directly from native display output at 192 × 108. Inspect the lower spray and the openings between small leaves.

| Connections and coverage | Start | Turn | Hold |
|---|---|---|---|
| Original profile | ![Start](near-0.png) | ![Turn](near-54.png) | ![Hold](near-108.png) |
| 16 primary, 4 second, 16 coverage | ![Start, dense](dense-0.png) | ![Turn, dense](dense-54.png) | ![Hold, dense](dense-108.png) |

## What was measured

The [camera](../../../tools/check_foliage_front.py) walks 1.65 m sideways from (−2.85, −3.45, 1.60) to (−1.23, −3.13, 1.60) and back. Horizontal field of view 44°. The aim shifts from (−1.12, −.30, 2.23) to (−.90, −.30, 2.49). The panel moves from phase .20 to .85 while the camera reverses and the wind advances to 3.6 seconds. The final 11 transitions hold position, light and wind. There are no camera cuts.

Each preview has 120 frames, one new camera path per pixel, seed 1, depth 12 and a fixed +.75 EV for display only. All calculations below use scene-linear luminance. The reference averages two separately seeded, 128-sample-per-pixel films at every pose, seeds 47001 and 88001. Reference noise is estimated by half their absolute difference. The average reference and this uncertainty estimate have the same variance when both estimators are independent and identically distributed. Absolute errors and noise use the sum of reference luminances floored at .01 as denominator. Signed mean bias uses the actual sum. Native RTX 5080 driver 2584739840, Vulkan synchronization validation enabled.

The primary guides mark 1,419,995 leaf observations. A near observation has a primary hit less than 2 m away, accounting for 72,480 samples. The final pixel may include several surfaces even when the jittered primary hits a leaf. The interior test requires four neighbours in the same part, which still permits adjacent leaves. The [visibility-age method](../motion/measurement.md) compares a material point to the previous nearest primary. Behind a leaf, a later leaf in the *same* part can be missed as a reveal.

## Error and motion

The original profile uses one direct connection at each vertex with a coverage setting of 4. At an ordinary leaf edge this can mean just two diagonal probes. More explicit light samples add shadow queries. A coverage query tests visibility inside the pixel. Extra light tests for unsupported fragments are charged to the coverage counter. In the table `N / B / C` means the requested number of primary connections, connections at the second vertex, and coverage setting. All other vertices use one connection. The profile comparison retains identical raw paths and guides where only coverage or history changed.

| N / B / C | All | Leaf | Near leaf | Far leaf | Leaf mean bias | Leaf flicker | Leaf hold flicker | Actual shadows + coverage per pixel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 / 1 / 0 | 28.11% | 61.68% | 34.64% | 64.14% | −28.12% | 47.24% | 63.00% | 1.80 + 0 |
| 1 / 1 / 4 spatial | 21.03% | 51.59% | 31.21% | 53.44% | −1.08% | 61.41% | 56.28% | 1.80 + 1.60 |
| 1 / 1 / 4 | 18.98% | 45.78% | 25.25% | 47.65% | −.71% | 47.24% | 39.23% | 1.80 + 1.60 |
| 1 / 1 / 8 | 12.37% | 30.11% | 19.91% | 31.03% | +.05% | 35.83% | 34.79% | 1.80 + 6.31 |
| 1 / 1 / 16 | 11.20% | 27.33% | 19.13% | 28.08% | +.21% | 33.84% | 33.97% | 1.80 + 12.12 |
| 8 / 1 / 4 | 16.46% | 38.76% | 20.97% | 40.37% | −.45% | 39.53% | 26.77% | 7.95 + 1.60 |
| 8 / 1 / 8 | 9.78% | 22.92% | 15.32% | 23.61% | +.29% | 27.78% | 23.50% | 7.95 + 6.31 |
| 16 / 4 / 16 | 8.25% | 19.18% | 13.95% | 19.66% | +.47% | 24.91% | 21.42% | 16.43 + 12.12 |
| Estimated reference noise | 3.44% | 6.16% | 4.33% | 6.33% | | | | |

There are about 2.70 primary and continued path segments per pixel in these measurements. Camera-relative flicker measures the absolute change in residual along the nearest valid surface correspondence in the interior. During the final hold, compare consecutive values at fixed screen pixels that hit leaves at both instants. The references repeat identically during this interval. Holding here still submits one path and one independent raw observation per frame. An interactive viewer can also accumulate a stationary mean.

**The overall recovery statistic hides the problem.** The original profile gives 4.15% absolute error across all 12,028 interior observations at reveal + 4. Of these, 11,204 hit the grey sweep. Only 303 hit a leaf, and their error is 51.77%. The densest listed profile lowers it to 25.78%. Exposure and sample count alone cannot certify the appearance of the foliage in motion.

## How much repeats across seeds?

Repeat the original profile at seed 65537. That preserves the camera sequence modulo 65536 while changing the paths. Primary observations and motion guides match exactly. Let X and Z be the two live measurements, A and B the references. Under independent path noise the expected per-run variance is estimated by `(X−Z)²/2`. Estimated uncertainty of the averaged reference is `(A−B)²/4`. Subtract half the path variance and the reference uncertainty from `((X+Z−A−B)/2)²` to estimate the portion that repeats. Sum before dividing. This estimate retains systematic errors and any residual shared by the same jittered coverage and reconstruction. It cannot establish the cause of the shared portion by itself.

| Support | Live path variation | Reference uncertainty | Repeats |
|---|---:|---:|---:|
| All leaves | 34.13% | 1.60% | 64.27% |
| Near leaves | 36.16% | 2.53% | 61.31% |
| Far leaves | 34.04% | 1.55% | 64.41% |

A further geometric check on the start pose found 8.7% of the 92,741 leaf probes in the eight-probe edge pattern had no primary leaf sample within 1.2% of their range in the nearest 3 × 3. At 3.5% tolerance, 3.9% of probes still had no match. Fine geometry can expose many unrelated layers under one part ID.

## Probe placement at fixed cost

The [CPU layout test](../../../tools/check_foliage_layout.py) traces the unmodified tree at time zero from two cameras. It applies each pattern to all 20,736 pixels, even where the preview would skip coverage. The comparator uses 256 points per pixel with bit-reversed row indices. Each cell below gives the mean absolute difference in nearest-leaf area as a percentage of one pixel, followed by the number of missed features. A miss means predicting no leaf or full leaf when more than 10% of that pixel should show the opposite. The finite reference can itself miss features.

| Probe pattern | Front walk start | Authored eye |
|---|---:|---:|
| 2 diagonal | 8.747% / 3,733 | 6.631% / 2,758 |
| 4 original | 6.054% / 1,735 | 4.581% / 1,298 |
| 4 rotated | 5.498% / 1,431 | 4.283% / 1,150 |
| 8 original | 3.621% / 431 | 2.747% / 363 |
| 8 proposed | 3.681% / 486 | 2.781% / 364 |
| 16 original | 2.446% / 79 | 1.860% / 55 |
| 16 proposed | 2.186% / 34 | 1.738% / 40 |

The four- and sixteen-point candidates reduce error in both views at equal ray counts. Keep the original eight-point pattern. These trials omit lighting, history and adaptive selection. Shader cost and motion quality still require native measurements.

## Repeat

Use a fresh folder for initial reference recording. Keep the same `--out` directory and vary only the analysis label for the remaining runs. Each result goes to `front.json` under its analysis folder. The optional control compares raw and guide bytes. The independent seed repeat checks the guide bytes and permits different raw colour.

~~~powershell
python tools/check_foliage_front.py front --exe $exe --references
python tools/check_foliage_front.py repeat --exe $exe --seed 65537
python tools/check_foliage_front.py front --pair repeat
python tools/check_foliage_front.py noCoverage --exe $exe --coverage 0 --control front
python tools/check_foliage_front.py spatial --exe $exe --display spatial --control front
python tools/check_foliage_front.py moreCoverage --exe $exe --coverage 8 --control front
python tools/check_foliage_front.py moreLight --exe $exe --nee 8 --coverage 8
python tools/check_foliage_front.py dense --exe $exe --nee 16 --bounce-nee 4 --coverage 16
python tools/check_foliage_rays.py walk --front out/foliage/front/front
python tools/check_foliage_layout.py out/foliage/front/front out/foliage/support/authored
~~~

The last two commands also require the [backlit walk and support controls](README.md#repeat). They check the illuminated gap, the 3 × 3 depth search and probe layout against independent triangle hits at time zero.
