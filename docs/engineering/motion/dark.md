# Thin shadows below the work board

The [walk to the opening](walk.md) exposed several black strokes and bright points on the floor. The camera passes the jug, then looks down under the board. The stems and chalk chips in this shadow can be thinner than a pixel. On this approach, estimating their indirect illumination from nearby surfaces reduced the average error on those small details from **7.43 to 3.33 display codes**. Bias moved from −2.85 to +0.84 codes. The detail is now slightly bright on average.

## Which hit caused the error?

The test uses window coordinates counted from the upper left at 720 × 405. At 5.75 seconds, frame 115 of the 20 fps route, check X from 0 to 159 and Y from 335 to 404 inclusive. The [diagnostic](../../../tools/check_dark.py) reads the raw film, surface guides and actual display bytes. Its optional CPU check uses the v37 recording of frames 104–115, seed 105, so the camera jitter and path sample indices agree with that portion of the longer walk.

- Double-precision ray intersections against the static room reproduced all 11,200 primary part IDs. The largest range discrepancy was 1.17 micrometres.
- At (137, 340) the jittered primary hit the floor. All four coverage rays hit the stems and chips, however. They drew their signal from two nearby margin hits, including a very bright return at (136, 340). The displayed value reached 60.30 against the original 2,048-path reference of 19.54.
- All 15 black pixels used margin hits for all four probes. All 14 pixels above 40 used at least one. In these 29 pixels, every probe had a matching primary in the coverage search. The [direct-only fallback for a missing hit](../../../shaders/support.comp) was never entered.
- The 29 pixels used 26 different margin primaries. In the 3 × 3 moment estimate, 24 had only themselves for support. Two had one additional sample. Their effective diffuse history ranged from 1 to 2.75 frames. Nineteen raw values were zero. On each of the seven nonzero primaries, a CPU reconstruction found an opaque blocker on all 16 proposed direct segments. The six diffuse and one glossy continuation directions pointed away from the panel. Their energy therefore came from later bounces. This check reconstructs the actual first scattering choice and light proposals, without estimating the later radiance on the CPU.
- Projecting the centroid of each affected margin footprint back by one frame left 26 comparable sites in view. All 13 that became black were above two codes in the preceding frame. Eleven of the 13 bright sites had been below 40. The other three locations entered from the left. Nearest display pixels can include a different proportion of floor, so these observations identify a transient problem without assuming constant illumination.

## Correction and paired results

The [reprojection pass](../../../shaders/reproject.comp) retains a count of compatible samples. On its last level the [spatial filter](../../../shaders/atrous.comp) checks for a thin, weakly supported opaque surface with little history. It looks for better-supported neighbours within 5 × 5, bounds their 3D distance and the distance to the donor's tangent plane, and averages their diffuse indirect signal before reapplying the observed material. The footprint is limited to 15 mm of separation and 8 mm off the supporting plane. Weight falls with separation, orientation disagreement and growing history. Direct and glossy terms remain separate. Moving rigid parts, leaves, glass and light sources are excluded.

Compare v44 (the shadow-ray correction in `e0d34c4`) with v46 (the indirect change in `adac3be`). The raw path and both guide buffers were byte-identical for every one of the 48 paired frames. The older v37 diagnosis predates the shadow-ray fix, so v44 supplies the paired control. All runs used the same camera jitter with separate path seeds, one path per pixel, a 12-vertex cap, 16 primary and 8 second-vertex light proposals, four coverage probes, +1.65 EV and the Reinhard shoulder. RTX 5080, driver 2584739840, synchronization validation enabled. The final frame has an independent 16,384-path native reference from v44, seed 330000, with one light proposal per vertex.

Each pair below reads **v44 → v46**. A display code is the weighted sum of the red, green and blue channels after tone mapping and sRGB transfer, using weights 0.2126, 0.7152, 0.0722 on the 0–255 scale. The reference keeps fractional codes. The crop contains 157 margin primaries, 7,439 floor primaries and 3,604 board primaries. The 16-code column counts absolute errors of at least 16 in the whole crop.

| Path seed | Black pixels | Above 40 | 16-code errors | Mean absolute error, crop | Mean absolute error, margins | Peak error, crop |
|---:|---:|---:|---:|---:|---:|---:|
| 105 | 15 → 0 | 14 → 0 | 44 → 2 | 1.073 → 0.958 | 7.634 → 3.163 | 40.02 → 20.25 |
| 65641 | 11 → 0 | 5 → 0 | 32 → 2 | 1.128 → 1.025 | 7.928 → 3.157 | 74.38 → 21.79 |
| 131177 | 11 → 0 | 2 → 0 | 24 → 1 | 1.068 → 0.987 | 6.809 → 3.183 | 34.88 → 17.28 |
| 196713 | 11 → 0 | 6 → 0 | 29 → 5 | 1.115 → 1.031 | 7.342 → 3.802 | 27.67 → 18.88 |

Across 44,800 observations the count of 16-code errors fell from 129 to 10. Errors of at least 10 codes fell from 288 to 74. Mean absolute error across the crop fell from 1.096 to 1.000 codes. At (137, 340) the result for seed 105 became 25.12 against 20.35. Pure black and above-40 counts describe this particular shadow, where these tails drew attention. They are unsuitable targets for arbitrary lighting.

For the 11 transitions, follow the stored motion vector to the nearest previous primary. Both ends must be floor or margin, at least one must be a margin, and the previous range must agree within 1.2% of the expected range. This keeps 1,517 links per seed. Across seeds the mean absolute display change ranged from 9.16–9.82 codes before the correction and 2.49–2.73 afterwards. Changes of at least 16 codes fell from 1,049 to 45 in 6,068 links. Light, coverage and view all change as the camera moves. This metric measures displayed variation, including real changes. Only the final pose has a high-sample reference.

## Reference noise and residual errors

The original v37 reference used 2,048 paths at seed 230000. Against that reference the same four pairs scored 7.55 → 3.52 codes on the margins, with 130 → 15 errors of at least 16 codes in the crop. The revised seed-105 crop had its largest apparent miss at (103, 359), where it displayed 23.63 against 44.53. The stored second moment gave an estimated standard error of 0.00575 on a scene-linear luminance of 0.00864. The independent 16,384-path recording at that pixel measured 0.002753 with an estimated standard error of 0.000088, or 22.76 display codes. The apparent miss shrank to 0.87 codes. Both the reference seed and shadow-ray handling changed between those recordings.

Seven of the ten remaining 16-code errors in v46 lie in the first three columns of the last four rows. At (0, 403), three seeds returned about 11.9 codes against 28.17. The primary has a single frame of history and only its own sample in the 3 × 3 neighbourhood. One nearby floor primary at (2, 401) passed the donor tests. Its weight of 0.293 gives the estimate about 3% influence. At (0, 402), four donors already have a combined weight of 1.109 and the first seed still gives 20.98 against 41.23. The edge limits the available evidence. Nearby floor lighting can also differ from the lighting on a sloped chip.

## Reproduction

Use a prepared [mapped room and tree](walk.md). Keep each binary and output path distinct. To repeat the paired test, compile the two revisions above and substitute the corresponding release executables. The first command records the 12 short poses and a quick 2,048-path reference. The second reuses its final pose to make the independent 16,384-path reference for the table. The last two score both builds against that same reference.

~~~powershell
python tools/check_dark.py out/dark/base out/dark/ref --exe out/motion/v44.exe --new-reference
out/motion/v44.exe out/grain/grain.json --elder fixtures/elder/V01.treegen --width 720 --height 405 --exposure 1.65 --reinhard --validate --depth 12 --route out/dark/ref.json --sequence out/dark/ref16k --record reference --samples 16384 --batch 8 --seed 330000
python tools/check_dark.py out/dark/base out/dark/ref16k --out out/dark/base-summary.json
python tools/check_dark.py out/dark/retest out/dark/ref16k --exe out/motion/v46.exe --control out/dark/base --out out/dark/retest-summary.json
~~~

For the other three seeds, use new live output names, keep `out/dark/ref16k` as the reference and add the same `--seed` to each build's capture command. Omit `--new-reference` on those runs. Omit `--exe` to verify existing recordings without launching the renderer. For the earlier failure, use the original four-probe analysis with `--legacy-probes`. The CPU probe reconstruction assumes that exact sampling sequence. The default score works from the captured display and does not infer coverage.

~~~powershell
python tools/check_dark.py out/walk/margins out/walk/margins-ref --legacy-probes --out out/dark/source-check.json
~~~

Recorded SHA-256 digests begin `c3dde4e996b49305` for v44, `4d90743458c237c4` for v46, `c73d8c287930f6eb` for the original reference frame and `fceee0a4d75d50a4` for the 16,384-path frame. These observations cover one controlled approach and leave other shadow transitions and geometry requiring review.
