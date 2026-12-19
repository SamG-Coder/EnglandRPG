# A turning view of a tilted surface

The [room](README.md) and [TreeGen elder](../foliage/bark-light.md) use separate responses. The question here is what happens at one fixed point as the eye moves. If its shading normal changes abruptly when it crosses the eye plane, the highlight or even the matte light can jump. A normal that faces the incoming light at a grazing triangle can also return more power than arrived. A fixed camera under uniform lighting can miss that second defect.

An exploratory CPU run on the seated board found 7,933 of 2,038,210 visible panel connections for which a lower bound on the earlier matte power exceeded the incoming power by over 1% in at least one channel. It sampled 49,577 sites in seven poses. The estimate includes visibility on the path from the panel and treats the outgoing hemisphere at that point as free. The fraction of connections does not measure their share of the light. The analytic bound below is the criterion for the revised model.

## Room diffuse

The [material](../../../shaders/material.glsl) records `opaque_response` as `projected_v1` in new capture reports. Let `g` be the face normal oriented to the hit side and `n` the oriented smooth normal after texturing. Both are independent of eye direction on a given side. They coincide on a flat untextured surface. Very steep smooth or mapped normals blend back toward their base between cosines 0.35 and 0.15.

For a linear pigment `ρ` in each channel, use the largest channel `p` to set the angular range. For a direction `w` above the face with height `z`, the signed projection `v` onto the tangent part of `n` changes sign under a half turn about `g`.

~~~text
m = clamp(1 / max(p, 0.000001) − 1, 0, 0.75)
t = n − g (g · n)
v = w · t
A(w) = 1 + m v / sqrt(v² + m² (z² + 0.16²))
D(o, i) = (1 + A(o) A(i)) / 2
~~~

Use `A = 1` for `m = 0`. Multiply the Lambert BRDF by `D` and keep cosine sampling about `g`. Interchanging eye and light leaves the result unchanged. The cosine-weighted mean of `A` is one by symmetry. The directional reflectance in each channel is thus at most `ρ (1 + m/2)` before the glossy split. This is at most one since `ρ ≤ p` and `m ≤ 1/p − 1` for nonzero pigment. This is an artistic choice of angular response with a power limit. A measurement of medieval glaze or wood would still be needed to set its strength.

## Gloss

The glossy normal `h` moves from the smooth normal to the face normal between roughness 0.48 and 0.67. Let `ci` and `co` be the positive cosines of the incident and viewing directions about `h`, and `zi` and `zo` the corresponding face cosines. The glossy component vanishes if any one is nonpositive. Otherwise multiply the mapped GGX transport by

~~~text
min(1, zi co / (zo ci))
~~~

After division by the incident face cosine the projected factor on the mapped BRDF is `min(ci/zi, co/zo)`. It is reciprocal. The outgoing integral stays bounded by the mapped one because its transport multiplier never exceeds one. The matte and single-scattered white gloss divide a unit budget in proportions `1 − spec` and `spec`. A rejected visible-normal trial consumes a sample. The multiplier applies only to radiance. The [path tracer](../../../shaders/trace.comp) keeps the original proposal in its mixed density. [Coverage probes](../../../shaders/support.comp) apply the same correction.

## Independent finite-light checks

Run each ignored GPU test separately on the Vulkan device with validation enabled.

~~~powershell
cargo test --release --offline --locked room_material_gpu -- --ignored --nocapture
cargo test --release --offline --locked tree_material_gpu -- --ignored --nocapture
~~~

The [room test](../../../src/room_test.rs) integrates a finite rectangle in angular coordinates in double precision. The pigment has zero blue, so blue measures gloss alone. Subtracting it from red and green isolates the two matte components. The [tree test](../../../src/tree_test.rs) uses a separate two-face diffuse derivation and a surface integral over the light. One of the three normal texels lies inside the steep-slope transition. The transmitted blue channel must be exactly zero. The CPU references refine from 8 × 8 to 16 × 16 camera points and from 64 × 64 to 128 × 128 light points. Refinement must change each channel by less than 0.2%.

Each native case traces 1,024 paths per pixel at 32 × 32 with seed 9831, a single panel proposal and no temporal filtering. At path depth one the direct estimator samples the panel. At depth two the visible-normal and diffuse paths can also reach the panel. Seven camera angles exercise both signs of the tilt. These are isolated tests of material evaluation and sampling. The camera, aperture proposal, cutouts, guides, wind, spatial filtering and temporal behaviour in the actual room need [separate checks](../motion/README.md).

| Sampled surface on the RTX 5080 | Cases | Largest relative channel error |
|---|---:|---:|
| Authored tilt, roughness 0.40 | 14 | 0.315% |
| Mapped, roughness 0.565 | 14 | 0.263% |
| Mapped, roughness 0.72 | 14 | 0.152% |
| Bark | 42 | 0.167% |
| Leaf facing the light | 42 | 0.167% |
| Leaf lit from behind | 42 | 0.059% |

All 168 cases passed the 1% limit. Both tests checked every raw channel and second moment for finite nonnegative values. Neither test reported a validation error. These references use the stated models. Cycles uses its own shading-normal treatment, so the [independent renderer comparison](crosscheck.md) measures another source of difference.
