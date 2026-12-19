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

There were 172,894 shaded interior observations. These include 117,185 room hits, 36,957 blades and 18,752 bark hits. The 16,628 reveals within one part overlap those categories. The 7,898 post-to-light hits are separate. At v123, summed reference standard errors were 2.55% of the shaded denominator. Neither held frame produced a geometric reveal. The shaded aggregate fell below the proposed 10% while three important subsets exceeded it. For example, at frame 58, (1487, 420), the filter estimated 0.093 and the reference was 0.876. A gap through several layers of blades occupied only a small part of the pixel.

## Where the light went

**Contact on the board.** At frame 104, (1519, 1019), the camera saw solid board. A local probe at the centre saw zero unblocked panel paths out of 65,536. One row above, 5.55% reached the panel. Similar pigment had allowed the lit board to supply light for the dark strip. Fresh matte contacts now keep the bounced estimate and reconnect the direct part from each of 16 subpixel hits using 16 panel samples. The local excess fell from 0.035994 to 0.003375. On about 7,000 affected board primaries over the 16 poses, absolute error fell from 24.05% to 9.42%. Extending the search by one pixel on upward-facing continuous surfaces improved a further 126 contacts beside the linen from 48.54% to 9.06%. These are affected-pixel tests. The broad room score scarcely moves.

**Bark seen through moving leaves.** A donor's indirect illumination is normalised for its orientation towards the room and restored at the bark probe's mapped normal. This is a reconstruction heuristic. The direct term has its own geometric back-face test. Using the mapped normal for that rejection as well made the bark too dark. A 0.005 pigment floor limits amplification in deep grooves. The live sampler also concentrates panel proposals in a rectangle bounding the part above the geometric horizon, keeping uniform support. The material remains the same.

**Mixed pixels.** Where a broad footprint includes several blades and wood, the fine pass needs to know how many probes saw each. A 24-bit integer in an existing temporary channel carries the blade count, missed wood count, sampled wood index, probe sequence size and prefix flag. It lets a missing piece of wood use its own direct connection. The renderer shares up to 4,194,304 extra camera rays and 3,145,728 paired lighting samples over eligible jobs. Those upper bounds exclude the initial coverage probes, bevels, missing-fragment work and the extra connections traced from each paired sample.

## Independent checks on what changed

The [raw comparison](../../../tools/check_tree_energy.py) matched all 37,324,800 primary guides across 18 native frames at v91 and v123. All 35,335,287 non-tree raw samples were identical. For 498,169 bark hits the raw mean changed −0.020%, with frame-grouped standard error 0.049 percentage points. For 1,491,344 blade hits the change was +0.069% with standard error 0.119 points. This one-seed comparison can expose large changes. It cannot rule out small transport bias. Average v123 query counts per pixel were 4.048 path, 11.385 shadow, 0.003 reflected and 4.093 coverage.

The live kernel reuses the primary intersection for all continuations, keeps each branch's proposal probabilities in both terms of the light weighting and records the branch policy in `tree_sampling`. Offline sampling remains independent. The shader variants specialise the camera mode, presence of glass and wavelet step. The settled image can skip redundant reconstruction work, but the temporal guides keep advancing. The pause test holds through 768 accumulated samples, switches power off and on, and moves again. Check darkness, convergence and the first moving frame separately from the [timed walk](performance-method.md).
