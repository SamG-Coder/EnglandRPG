# A moving panel seen through an opening

The [interior](../aperture/README.md) has an opaque wall between most of the light and the room. Uniformly sampling the whole rectangle usually finds a wall. [The native proposal](../../../shaders/lighting.glsl) projects the near and far faces of a rectangular opening from each shading point and intersects those intervals with the light in its current pose. The hint has the panel's orientation and is measured in metres. No lighting is stored. Neither occupancy nor geometry changes as a result of this hint.

For a non-degenerate intersection of fractional area f, choose a uniform point inside with probability 0.96, else a uniform point anywhere on the panel. Relative to a uniform density the factor is 0.04 outside and 0.04 + 0.96/f inside. An empty or unhelpful intersection falls back to the original full-panel distribution. Compute the same density for a sampled BSDF ray hitting the source. The connection still needs a shadow ray. The proposal cannot make an occluder transparent.

One primary path may use N direct connections at its first opaque vertex. Use a single random shift of N points, with the same marginal density. Weight the competing power heuristic with N times the light density and use the complementary weight for a continuation reaching emission. The last scattering vertex has no competitor. The option `--nee 1|2|4|8` controls the first vertex. Secondary scattering vertices use one explicit connection. `--uniform` disables the hint, including during animated replays. This is still one rectangular emitter.

## Cross-check

Run `python tools/check_portal.py $exe $work`. Use a new folder and a Vulkan validation installation. Compare disjoint seed ranges, 18 vertices, batch 8, no display processing. The mask is the same for all proposals, taking pixels with max channel of the three-way average below 1. Fail if any channel mean differs by more than 1%. The decoy predicts an aperture underneath an intact and fully visible light. A hard clip would wrongly lose energy here.

| Test | Uniform Y | Guided Y | Guided, 4 connections Y |
|---|---:|---:|---:|
| Decoy, 160², 8192 paths | .1041580 | .1041367 | .1041637 |
| Opening start, 256², 4096 paths | .0100997 | .0100779 | .0100859 |
| Opening middle | .0219355 | .0219199 | .0219214 |
| Opening end | .0399681 | .0399695 | .0399675 |

A separate matched 512² run with 4096 paths compared against Cycles. The shaded mask used max RGB in Cycles below 1. Uniform native seed 1, guided seed 95000, Cycles seed 37. At the three poses, uniform and guided shade means differed by at most 0.040% per colour channel. Relative L2 to Cycles fell from 8.00 to 6.67%, 4.53 to 3.44% and 3.54 to 2.42%. The [glossy normal convention](../aperture/README.md) remains a separate variable.

The [walking measurement](measurement.md) exposed a different problem. More connections reduced raw noise without solving slow temporal response. At 384 × 240 the shaded single-path RGB relative L2 was 224% without the hint, 134% with the hint and one connection, 95% with four and 89% with eight. Reconstructed interior absolute error four frames after reveal was 19.73%, 15.38%, 14.11% and 13.86% respectively. All missed the initial goal. Changing history weight with scene travel instead of interpolating frame counts reduced the 4-connection average interior error from 21.13% to 13.79%. Error four frames after reveal was still 14.01%.
