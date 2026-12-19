# How much error comes from the reference?

On the [walk to the opening](walk.md), the v61 reconstruction differs from the pooled reference by **10.433%** in shaded interiors four frames after a reveal. The estimated noise in that reference is **1.728%** on the same observations. Finite sampling accounts for some of the discrepancy. Considerable error remains in the live reconstruction.

These saved films cover 120 poses at 10 Hz, 384 × 216, with a 62° horizontal lens, a moving light, shutter and elder, and no cuts. Four frames here span 0.4 seconds. Use a separate playback test for the timing and appearance of a 60 Hz walk.

| Film or estimate | Centre RGB L2 | Shaded Y absolute | Interior Y absolute | Interior Y at reveal +4 | Interior flicker |
|---|---:|---:|---:|---:|---:|
| v57 spatial only | 3.099% | 15.934% | 10.563% | 13.790% | 13.115% |
| v57 temporal | 3.090% | 13.957% | 8.910% | 11.511% | 9.514% |
| v61 temporal | 3.087% | 13.605% | 8.653% | 10.433% | 9.161% |
| Estimated pooled reference noise | 0.358% | 1.769% | 1.536% | 1.728% | 2.108% |

The raw film hashes match across the live runs. The [measurement masks](measurement.md) include 8,515,212 interior observations, 63,112 of them at age four, and 7,974,212 linked pairs for flicker. The same v61 reconstruction scores 10.873% at age four against A alone and 10.519% against B alone. The single-film masks include 63,119 and 63,113 observations respectively. A sample near the shade threshold can change membership as the reference converges.

## Estimating the noise

Both references use depth 12, one light sample per vertex and the same leaf response. Film A has 4,096 paths per pixel starting at seed 110000. Film B has 8,192 starting at 230000. The live run starts at 1. The [checker](../../../tools/check_motion.py) checks seed ranges, scene paths, mesh counts, camera, light, step and rendering settings. Use the same assets and transport model for both references. Paths and mesh counts cannot detect every edit to a material.

For independent film means A and B with sample counts n and m, pool the linear RGB and second luminance moments as `(n A + m B) / (n + m)` **before** selecting shaded pixels. Under equal per-path variance V, the difference A − B has variance `V (1/n + 1/m)`. Multiplying it by `sqrt(n m) / (n + m)` gives the variance of the pooled mean, `V / (n + m)`. In this pair the scale is √2/3.

The `reference_noise` fields use that scaled difference with the same masks and denominators as the live scores. Flicker differences follow the same motion links since each film reuses its seed range across poses. As a cross-check, `y_se` sums the per-pixel standard errors from the pooled second moment and divides by the same floored luminance sum. This gives 1.911% for interiors and 2.136% at age four. A Gaussian error model predicts mean absolute errors about 0.798 times those values.

The noise row estimates a scale. Individual errors can fall below it. Absolute errors do not add linearly, and both films may share systematic bias. Keep the measured scores intact.

## Recheck the saved films

Run from the repository root with Python and NumPy. Omitting `--also` retains the single-reference output.

~~~powershell
New-Item -ItemType Directory -Force -Path out/pair | Out-Null
$tour = 'out/motion/tour'
python tools/check_motion.py "$tour/v57" "$tour/refA" --also "$tour/refB" --spatial "$tour/v57sp" --out out/pair/v57.json
python tools/check_motion.py "$tour/v61" "$tour/refA" --also "$tour/refB" --out out/pair/v61.json
~~~
