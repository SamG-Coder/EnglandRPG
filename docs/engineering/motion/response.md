# Quiet surfaces and moving shadows

A quieter image can leave the previous lighting visible for longer. On the [walk to the opening](walk.md), v63 had less [interior flicker](measurement.md) than v66, 8.182% against 8.396%. But where the scene darkened, v63 stayed **13.740% too bright** on average by the signed measure below. The corresponding v66 error was **6.795%**. Check both alongside the [pooled motion scores](reference-noise.md).

## Reproduce the comparison

The [CPU checker](../../../tools/check_response.py) reads saved analysis and reference films. From the project root, with Python and NumPy, run

~~~powershell
New-Item -ItemType Directory -Force -Path out/pair | Out-Null
$tour = 'out/motion/tour'
python tools/check_response.py "$tour/v57sp" "$tour/refA" --also "$tour/refB" --compare "$tour/v61" "$tour/v63" "$tour/v66" "$tour/v69" --out out/pair/response.json
~~~

Add new analysis folders after `--compare`. All compared filters must have identical raw films and guides, including motion, roughness, normals and ranges. For an individual replay omit `--compare`. Keep the same assets and transport model across the captures. The checker verifies the reported scene paths, part names and geometry counts, camera steps and lights, leaf response, and independent reference seed ranges.

These controls use 120 poses at 10 Hz, 384 × 216, live seed 1. There are 119 adjacent pairs. The two native references contribute 4,096 and 8,192 paths per pixel, respectively, starting at 110000 and 230000. The masks come from geometry and the references alone. All outputs have identical support.

| Film | Quiet absolute error | Against change | Brightening | Dimming | Smooth lag projection | Detail gain |
|---|---:|---:|---:|---:|---:|---:|
| v57sp, spatial only | 5.834% | 3.612% | 4.622% | 2.726% | 0.511 | 0.734 |
| v61 | 4.469% | 5.819% | 5.174% | 6.386% | 0.817 | 0.679 |
| v63 | 5.035% | 9.852% | 5.425% | 13.740% | 1.297 | 0.614 |
| v66 | 4.207% | 6.205% | 5.534% | 6.795% | 0.876 | 0.645 |
| v69 | 4.200% | 6.110% | 5.408% | 6.726% | 0.856 | 0.654 |

The v66 filter reduces absolute error on quiet surfaces compared with v61. Its signed error increases slightly during changes, and it retains less fine detail. On the small-motion subset, v61 to v66 changes quiet error from 4.660% to 4.515% and signed error during changes from 5.267% to 5.614%. The pooled reference noise estimate is 0.794% on all quiet observations and 1.057% on changes. Quiet errors can also reflect texture loss or systematic shading errors.

## Receiver motion

[Reprojection](../../../shaders/reproject.comp) retains the fast turnover of both direct and bounced light on rotating objects, tracked reflections and glass. Other surfaces can accumulate indirect light longer through small changes of the hinge angle and wind. The direct estimate still reacts faster. The local variance test, emitter power ratio, history validation and sudden cuts are unchanged. The initial trial v63 slowed light turnover everywhere, leaving an obvious positive residual on dimming. v66 restored the faster response on the moving objects. v69 also restored the original sensitivity to panel travel for all receivers.

| Live film | Interior absolute | Interior flicker | Interior at reveal +4 | Peak absolute bias on slow emitter sweep |
|---|---:|---:|---:|---:|
| v61, earlier filter | 8.653% | 9.161% | 10.433% | 1.80% |
| v63 | 9.538% | 8.182% | 9.583% | 6.71% |
| v66 | 8.376% | 8.396% | 9.734% | 3.93% |
| v69 | 8.357% | 8.467% | 9.798% | 1.80% |

The last column uses the [separate fixed-receiver test](lightchange/README.md) at four light proposals per primary. The earlier-filter control for this test used v62. Its leaf coverage change cannot affect this scene. The other columns use the [same pooled references and masks](reference-noise.md). The 10% target at four frames holds for this seed and guided route. The [faster 60 Hz turn](takeover.md) still gives 16.73% across its 3,009 selected shaded interiors. The two tests cover different motions and time intervals. Neither establishes full-resolution stability.

## Follow a surface between frames

Use scene-linear luminance. The previous reference film integrates over each pixel. Correct the recorded primary motion by subtracting the current [camera jitter](../../../src/renderer.rs) and adding the previous jitter. Bilinearly sample the earlier reference at that position. Scale by the ratio of the current and previous peak light powers. Skip the first frame, cuts and power ratios outside 0.02–50, including recovery from zero power.

* `valid` has 6,844,564 observations. Both ends pass the shaded interior test with four direct neighbours on the same part. Keep opaque surfaces with roughness at least 0.35, excluding leaves and bark. The previous taps must match the full tag, have a normal dot product above 0.95 and agree with the expected range within 2 mm plus 1.2% of the old depth. Renormalise only when over 99.9% of bilinear weight survives.
* Write T for the pooled current luminance and D for the larger of T and 0.01. Define detail as luminance minus the mean of the pixel and its four direct neighbours. `smooth` keeps 5,701,716 observations where this five-pixel range is below 0.25 D and absolute detail below 0.08 D.
* Define Δ as T minus the power-adjusted prior value. Compute ΔA and ΔB separately from the two independent films. Within `smooth`, `quiet` requires both |Δ| and |ΔA − ΔB| below 0.03 D. This selects 2,303,147 observations. `signal` requires |Δ| above 0.05 D and above 1.5 |ΔA − ΔB|. Of these 376,604 observations, 152,717 brighten and 223,887 dim. The gap keeps uncertain changes out of both groups.
* `small` restricts `smooth` to corrected motion below four pixels and light centre travel below 0.00135 times the sum of the emitter half-axis lengths. This selects the lower quarter of panel travel on this walk. `quiet_small` and `signal_small` contain 263,764 and 29,290 observations. The shutter and wind can still move.

## Read the scores

For reconstructed luminance Y, `y_abs` is the sum of |Y − T| divided by the sum of D. The first table uses this on `quiet`. The next three columns show `against_change` on `signal`, `bright` and `dim`. Sum `−sign(Δ) (Y − T)` and divide by the same denominator on each mask. Positive values indicate a result that is too dark during brightening or too bright during dimming. The JSON stores ratios. A missing denominator yields null.

The `lag_projection` column uses `smooth`. For current film means A and B, sum `−0.5 ((Y − A) ΔB + (Y − B) ΔA)` and divide by the sum of `ΔA ΔB`. Pairing each error with the other reference's change avoids the direct self-correlation of finite path noise. A uniform plane replaying its previous value exactly during a step scores one. The `detail_gain` column uses `valid`. Sum the product of live and pooled detail, then divide by the sum of the product of A and B detail. A lower value indicates weaker agreement with fine reference contrast.

**Treat these projections as comparative signals.** The spatial-only control already scores 0.511 on the smooth lag projection. A moving texture, an imperfect correspondence, spatial filtering and selection using noisy references all affect the result. The projection cannot give a latency in frames or isolate light motion from every other cause. Use the [fixed-camera light-change control](lightchange/README.md) to measure settling after a known step.
