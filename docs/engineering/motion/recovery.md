# Recovery after a fast turn

20 December 2026 · [Phase 2B](../../production/plan.md) · [Test index](README.md)

When the foreground post slides away, the renderer has little history for the newly exposed board and tree. A bad estimate is easy to hide if most of the measured pixels land on the bright panel. The principal measurement here is the **shaded interior four frames after exposure**. The bright panel has a separate score. The real-time reconstruction can trade bias for stability. The raw path tracer and its offline reference still need separate checks.

## Same movement, different estimates

Use the [183-step handover](takeover.md), [CPU visibility check and native replay commands](occlusion.md) and [transport comparison](tree-return.md). The sequence runs at a simulated 60 Hz. It includes a 2.366 m sidestep and return, a turn reaching 239.6°/s, zoom, light motion, wind and a moving shutter. At 1920 × 1080, 15 moving poses and two held poses were scored. The history advances at every intervening step. A sixteenth frozen pose covers the hold. These results describe the selected poses.

RTX 5080, driver 2584739840. Revised board, surface normals, four-state micromaps at level 5, depth 12, live seed 1, 16 primary and eight secondary light proposals, coverage 4. The same 4,096 and 8,192 independently seeded **raw** paths per pixel give the pooled reference for every row. Sum absolute errors in linear luminance and divide by summed reference luminance with a 0.01 floor per observation. Bias keeps the sign. All figures in the table are percentages.

| Version | Shaded interior | Bias | Room | Blades | Bark | Same part | Post to light |
|---|---:|---:|---:|---:|---:|---:|---:|
| v91, before [tree sampling changes](tree-return.md) | 11.75 | −0.74 | 5.55 | 15.89 | 13.96 | 17.34 | 0.083 |
| v118, contact and bark reconstruction | 8.82 | −0.39 | 5.55 | 10.52 | 11.12 | 11.29 | 0.049 |
| v123, `6f40b09` | 8.75 | −0.40 | 5.55 | 10.51 | 10.73 | 11.28 | 0.049 |
| v147, `ff2ba00` | 8.67 | −0.46 | 5.40 | 10.45 | 10.73 | 11.18 | 0.049 |

There were 172,894 shaded interior observations. These include 117,185 room hits, 36,957 blades and 18,752 bark hits. The 16,628 reveals within one part overlap those categories. The 7,898 post-to-light hits are separate. At v123, summed reference standard errors were 2.55% of the shaded denominator. Neither held frame produced a geometric reveal. The shaded aggregate fell below the proposed 10% while three important subsets exceeded it. For example, at frame 58, (1487, 420), the filter estimated 0.093 and the reference was 0.876. A gap through several layers of blades occupied only a small part of the pixel.

## Where the light went

**Contact on the board.** At frame 104, (1519, 1019), the camera saw solid board. A local probe at the centre saw zero unblocked panel paths out of 65,536. One row above, 5.55% reached the panel. Similar pigment had allowed the lit board to supply light for the dark strip. Fresh matte contacts now keep the bounced estimate and reconnect the direct part from each of 16 subpixel hits using 16 panel samples. The local excess fell from 0.035994 to 0.003375. On about 7,000 affected board primaries over the 16 poses, absolute error fell from 24.05% to 9.42%. Extending the search by one pixel on upward-facing continuous surfaces improved a further 126 contacts beside the linen from 48.54% to 9.06%. These are affected-pixel tests. The broad room score scarcely moves.

**Bark seen through moving leaves.** A donor's indirect illumination is normalised for its orientation towards the room and restored at the bark probe's mapped normal. This is a reconstruction heuristic. The direct term has its own geometric back-face test. Using the mapped normal for that rejection as well made the bark too dark. A 0.005 pigment floor limits amplification in deep grooves. The live sampler also concentrates panel proposals in a rectangle bounding the part above the geometric horizon, keeping uniform support. The material remains the same.

**Mixed pixels.** Where a broad footprint includes several blades and wood, the fine pass needs to know how many probes saw each. A 24-bit integer in an existing temporary channel carries the blade count, missed wood count, sampled wood index, probe sequence size and prefix flag. It lets a missing piece of wood use its own direct connection. The renderer shares up to 4,194,304 extra camera rays and 3,145,728 paired lighting samples over eligible jobs. Those upper bounds exclude the initial coverage probes, bevels, missing-fragment work and the extra connections traced from each paired sample.

## Small gaps through several leaves

The initial sixteen coverage rays can all miss a narrow opening. A large separation in the blade hits is a clue that the camera sees several layers. With no bright neighbour, a pixel footprint between 1.2 and 5 mm and a distant blade past the depth guard, v140 tries an independent series of up to 256 visibility rays. These jobs share a separate budget of 2,097,152 additional rays. A small opening may still be missed when the samples stay on a single layer.

Compare v123 and v140 over 1,255,440 jittered blade hits on the sixteen native poses. Only 1,485 estimates changed by more than 0.000001 in linear luminance. In this affected set, errors below −0.5 fell from 700 to 11, and errors above +0.5 rose from zero to 11. Across **all** blade primaries there were still 16,940 below −0.5 and 17,125 above +0.5. These hits include bright silhouettes. The shaded-interior table above makes a different selection.

| Frame and pixel from upper left | v123 | v140 | Reference |
|---|---:|---:|---:|
| 25 (925, 226) | 0.119 | 0.636 | 0.759 |
| 58 (1487, 420) | 0.093 | 0.771 | 0.876 |
| 58 (1490, 157) | 0.053 | 0.053 | 0.597 |
| 125 (1525, 414) | 0.131 | 0.805 | 0.751 |

## When the light passes below a rounded face

On the lip of the timber opening, a neighbouring face can see the light when the current triangle cannot. The original filter spread that light across the turn in the surface. v147 rejects a direct diffuse contribution on a rough matte triangle when even the highest corner of the panel is behind it. Near the change of side it traces the actual subpixel surfaces and reconnects their light. Just rejecting the direct estimate at the primary hit left a severe bright stripe. The coverage test was necessary too.

For this check the jittered primary and all four immediate neighbours must hit the same part. Compare all sixteen selected poses, with the two later held controls reported separately. Convert each channel using +1.65 stops, Reinhard and the sRGB transfer, then take a luminance-weighted sum on the 0–255 scale without rounding. Linear values in the table use the same floor as above.

| Timber opening, 2,836,095 observations | Linear absolute | Linear bias | Display MAE | Display RMS | Above +40 | Below −40 |
|---|---:|---:|---:|---:|---:|---:|
| v140 | 5.37% | −0.51% | 1.883 | 5.040 | 11,458 | 7 |
| v147 | 4.82% | −1.07% | 1.407 | 2.431 | 42 | 1 |

Frame 78 at (815, 669) fell from 162.0 to 34.6 against 43.8. Across all 29,833,093 room interiors, linear absolute error fell from 4.915% to 4.771%. The separate frame timbers went from 0.971% to 1.039%, and the fruit from 10.06% to 10.26%. The shutter remained at 6.38%, with 1,403 errors above +40. The [full-size view of the fruit](walk-302.png) also shows [tiny contours in the shade](seams.md) where interpolated specular weight crosses the 0.03 cutoff. Across the 18 retained frames, average coverage queries rose from 4.399 to 5.412 per pixel. The path, shadow and reflection counts stayed at 4.048, 11.385 and 0.003.

Use the [surface comparison](../../../tools/check_room_edges.py) with a fresh report name after the [native capture](occlusion.md). Keep frame 170 as well as the moving poses and both late controls.

~~~powershell
python -B tools/check_room_edges.py out/hd/live out/hd/refA out/hd/refB --output out/hd/surfaces.json
~~~

## Independent checks on what changed

The [raw comparison](../../../tools/check_tree_energy.py) matched all 37,324,800 primary guides across 18 native frames at v91 and v123. All 35,335,287 non-tree raw samples were identical. For 498,169 bark hits the raw mean changed −0.020%, with frame-grouped standard error 0.049 percentage points. For 1,491,344 blade hits the change was +0.069% with standard error 0.119 points. This one-seed comparison can expose large changes. It cannot rule out small transport bias. Average v123 query counts per pixel were 4.048 path, 11.385 shadow, 0.003 reflected and 4.093 coverage.

The live kernel reuses the primary intersection for all continuations, keeps each branch's proposal probabilities in both terms of the light weighting and records the branch policy in `tree_sampling`. Offline sampling remains independent. The shader variants specialise the camera mode, presence of glass and wavelet step. The settled image can skip redundant reconstruction work, but the temporal guides keep advancing. The pause test holds through 768 accumulated samples, switches power off and on, and moves again. Check darkness, convergence and the first moving frame separately from the [timed walk](performance-method.md).
