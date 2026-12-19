# Four frames after the post moves aside

**Phase 2B controlled test.** Much of the remaining error in the [mapped room](../grain/README.md) survives when four different path samples share the same point on the camera film. On the board in particular, the eye can move across a narrow joint without seeing a change of part number. The moving arm of the shutter and a fully visible light do not explain every error.

## Measurement

[The diagnostic](../../../tools/check_reveal.py) uses [the same visibility ages](measurement.md) as the main check. At age four it examines only the shaded interior, where the four direct neighbours share the part and the shaded mask. A single part can contain many separate pieces. This matters when interpreting “interior”.

The camera follows the original 120-frame linear aperture sweep without the elder. The 384 × 240 experiments use the v32 reconstruction, one new path, depth 12, primary and secondary light counts 16 and 8, coverage 4, seed 1, 65537, 131073 or 196609, portal enabled and no warmup. The recorded adapter is the RTX 5080, driver 2584739840. The +1.65 EV Reinhard preview plays no role in the measurements. The unfiltered 16,384-path references use seeds 110000 and 230000 and the same poses with one explicit light connection per vertex. No seed intervals overlap.

Average the two references before making the mask. Both the camera jitter and the primary guides are identical across the four live films. The script checks all frames. The spatial ablation must also have the same raw samples as the first live film. Confidence is the age recorded by the renderer and may differ from the observed time since a reveal.

All percentages of luminance error use the sum of reference Y with a floor of 0.01 per pixel. The label **weight** is that denominator's share of the full mask. **Live** averages absolute error over all four plays. **Mean film** averages the four outputs first, then takes the absolute error. **Spread** averages the per-pixel population standard deviation of those four outputs. **Bias** retains the sign. These statistics are related and cannot be added. The mean film retains both spatial errors and some path noise. The reference half-difference averaged 0.93% on the same observations.

| Surface | Observations | Weight | Live | Mean film | Spread | Bias |
|---|---:|---:|---:|---:|---:|---:|
| Whole mask | 61,961 | 100% | 9.87% | 8.77% | 4.30% | +0.36% |
| Working board | 7,024 | 43.90% | 8.89% | 8.69% | 1.78% | −0.11% |
| Walls | 24,487 | 32.69% | 8.97% | 7.39% | 5.65% | +0.78% |
| Opening | 8,126 | 8.66% | 14.44% | 12.76% | 6.72% | +2.76% |
| Jug | 803 | 1.21% | 21.80% | 17.04% | 15.06% | +1.50% |
| Bowl | 249 | 0.72% | 23.23% | 21.90% | 7.08% | −0.62% |
| Fruit | 292 | 1.10% | 27.21% | 25.02% | 9.02% | +2.89% |
| Linen | 112 | 0.98% | 8.33% | 7.70% | 3.43% | −6.22% |

History already helps. For seed 1 the spatial film has 12.44% error and temporal reconstruction has 9.90%. Only 0.50% of the weight has confidence below two, although that group has 37.77% error. Confidence of at least 3.8 covers 98.59% of the weight. Removing the known jitter from the motion vectors gives 10.31% error on movement below half a pixel and 8.86% above it. The two groups contain different surfaces. These observations give little support for relaxing rejection globally or blaming camera speed alone.

## Which pieces meet inside a pixel?

For seven static assemblies the checker reconstructs each jittered ray and finds a triangle using the saved depth. It compares the range and barycentric coordinates against nearby triangles in the BlenderCLI export. It joins faces sharing an exact vertex position within one assembly, so duplicating a vertex for a UV seam does not by itself split the surface. All 125,269 distinct hit witnesses met a tolerance of 20 micrometres on the combined depth and barycentric score. The worst score was 11.33 micrometres. Tied intersections and pieces in exact contact can be ambiguous. This classifies the existing samples and makes no claim that a subpixel hit is present everywhere between them.

For each centre inspect eight neighbours. The v32 edge test triggers on a different tag or a depth difference exceeding 3.5% of the central range. Three disjoint groups partition this interior mask.

| Group | Observations | Weight | Live | Bias | Share of absolute error |
|---|---:|---:|---:|---:|---:|
| Original edge test | 3,483 | 5.57% | 16.46% | +0.22% | 9.28% |
| Otherwise a normal dot below 0.85 or another connected piece in the same assembly | 7,828 | 11.16% | 22.20% | +6.46% | 25.09% |
| Remaining samples | 50,650 | 83.28% | 7.78% | −0.45% | 65.63% |

The opening has 34.24% error at same-part component boundaries and 10.57% elsewhere. The board has 24.53% at such boundaries and 7.65% elsewhere. The bowl is a single connected mesh. An abrupt change in shading normal accounts for 73.17% of its weight and 73.84% of the weight on the fruit. By contrast the jug has a 15.06% spread across seeds. Its glossy lobe also warrants independent treatment. Linen has only 112 observations and a significant negative bias even on its smoother portions.

The following examples have no edge signal in the original coverage pass. Indices begin at zero and coordinates are measured from the upper left.

| Assembly | Frame | Pixel | Reference Y | Four-play mean Y |
|---|---:|---|---:|---:|
| Board joint | 36 | 223, 177 | 0.2673 | 0.4862 |
| Opening | 74 | 146, 36 | 0.2935 | 0.5414 |
| Jug | 82 | 129, 157 | 0.0347 | 0.0984 |
| Fruit | 50 | 197, 178 | 0.1859 | 0.0220 |

## Test a targeted remedy

Among crossings the original detector skipped there are 665 on the board and 1,170 in the opening. A normal dot below 0.85 detects only 492 and 380 respectively. Testing a difference greater than 0.06 in the stored atlas UVs, rounded to half precision, catches every one of those crossings in these captures. The two tests together flag 8,015 additional observations across the mask, carrying 25.42% of its error. No additional flags occur on the wall. The threshold depends on these charts and this camera. False positives include actual UV seams, and a seam narrower than the primary lattice can still escape both tests.

A candidate shader can use that signal to select extra coverage rays. Matching by part and a loose depth threshold alone may still assign an adjacent bright board top to a darker bevel. Test the subray's chart and orientation as well. For a fragment with no matching primary, evaluate its light on the observed surface. Check dark indirect support and nearby occluders separately. The figures above measure **detection**. A reduction in error requires a separate native replay and review of its wider impact.

## Reproduce

Keep the two reference folders named `refA` and `refB` under `out/motion/grain`. The label `v32` selects the first film, `v32sp` the matching spatial film and `v32s65537`, `v32s131073` and `v32s196609` the remaining live films. Keep the corresponding packed room binary and JSON header at the path recorded by the replays.

~~~powershell
python tools/check_reveal.py out/motion/grain --out out/reveal/baseline.json
~~~

Choose a fresh output file. To compare a new seed-1 reconstruction on those exact groups, add `--candidate PATH` pointing to its analysis folder. The script rejects a different primary guide, camera, light or pose. Compare the candidate to the **seed 1** column. The mask stays fixed even if the candidate's support rule changes. This CPU check measures one phase of a reveal and omits broad performance and human review.

## Subpixel replay

The first chart-aware pass (v47) improved shaded RGB error but increased mean age-four error from 9.90% to 10.25% on seed 1 against the pooled reference. At frame 75, column 143, rows 77 and 78, the left jamb brightened to about 0.73 while the reference measured 0.013. The nearest primary with a matching chart and orientation sometimes belonged to the sunward edge of the same reveal. The [revised probe](../../../shaders/coverage.comp) also tests distance to the plane of the hit and uses rotated four-point offsets. A different face cannot donate light just because it belongs to the same timber. At one-pixel scale the geometric test remains approximate.

Using exactly the same 61,961 observed interior reveals, v48 against the pooled reference measured **9.74%** on seed 1. The missed group fell from 21.79% to 20.79%, the existing edge group from 16.17% to 15.22% and the low-confidence group from 37.39% to 27.06%. Smooth interiors changed from 7.89% to 7.90%. Against reference A, the v46 to v48 shaded RGB relative L2 changed from 23.50% to 18.15% and shaded absolute luminance error from 10.22% to 9.32%. Both replays preserve the v44 direct visibility fix. The remaining error is concentrated in localized features. The pooled scene contains no elder.
