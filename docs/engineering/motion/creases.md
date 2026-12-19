# Shadowed edges and gaps in the canopy

The [bevel test](support.md) exposed a second problem. Even with the right part and UV, the nearby sample could be on a face looking away from the light. Mixing those normals creates a bright streak or a dark seam along the inside of the opening when you turn.

## Edge lighting

At a sharp change of normal on one opaque object, trace 16 primary positions. Use the nearby estimate of broad bounced light, but give a distinct face its own direct visibility and glossy connections. Compare the donor normal with the actual oriented triangle. A dot below 0.999 requests new connections. The crease trigger is a dot below 0.85 between neighbouring guides. These are reconstruction heuristics. They can miss curvature and introduce bias. The raw integrator keeps its regular materials, samples and multiple importance weights.

A solid bevel and a branch can occur in the same pixel. Keep the exact bit mask of solid samples and a separate representative and weight for the unsupported remainder. A branch can no longer cause every missing wood and stone fragment to inherit the same direct estimate. Along the original [fast turn](takeover.md) the 42 opening creases near the shutter fell from 36.22% absolute error at age four in v76 to 10.02% in v82. An individual result worsened at (263, 100) in frame 117. Changes in the locations of rays and their occluders matter at that scale.

For an opaque reflecting triangle, the maximum signed height of the panel is the projected centre displacement plus the absolute projections of both half axes. Below −0.1 mm the entire panel is behind the triangle. Omit these zero-valued direct connections. Keep the path's random draw and sample count for the continuing path. Transmitting surfaces retain their full test. With the bound disabled and enabled on v86, all 183 raw films, guide buffers, filtered results and display bytes agreed exactly on the RTX 5080. The number of extra reconstruction rays fell from 592,472,173 to 588,435,146.

## Foliage

For a backlit leaf with a projected footprint over 5 mm, refine the measured fraction of directly visible panel light. Keep the conditional colour of the other hits. Only refine when some of the first samples saw a surface, and preserve the [opaque sheet test](../foliage/README.md) for continuous regions. Separate the number of eligible blades from the queue of bevel jobs. Pixels zero and one have implicit slots so that the two queue counters fit, including on a one-pixel film.

Use a fixed two-dimensional Sobol sequence of at most 1,024 positions. Each new point enters gradually over the last quarter of the sequence. Increasing the count preserves earlier locations. Limit the extra visibility work to 4,194,304 rays per frame in total and taper its weight for a tight budget. These checks can still miss a tiny opening, especially on a large, distant crown. They do not refine the indirect paths.

At four of the previously [missed openings](tree-reveal.md) the revised method sampled some visible light. The extra samples can overshoot. These are the linear luminances on the revised placement at live seed 1.

| Frame | Pixel | Earlier fixed 16/32 | v82 separate grid | v84 nested sequence | Pooled reference |
|---:|---|---:|---:|---:|---:|
| 25 | 211,68 | 0.165 | 0.458 | 0.449 | 0.373 |
| 118 | 272,33 | 0.055 | 0.064 | 0.146 | 0.196 |
| 124 | 255,68 | 0.056 | 0.792 | 0.947 | 0.730 |
| 124 | 254,74 | 0.071 | 0.517 | 0.514 | 0.493 |

The first column of measurements is the historical v57 capture with the original fruit placement. v82 and v84 use the [revised board](../grain/seating.md). The 120-frame 384 × 216 guided walk on that board measured 7.33% interior error, 7.45% motion-compensated residual and 8.34% at age four on v86, with 12,288 reference samples per pixel. The 320 × 180 fast turn measured 11.22% at age four on the original sample-grid test and 16.95% on the [geometric test](occlusion.md). The turn still needs work.
