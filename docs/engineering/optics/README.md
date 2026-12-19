# Optical controls for phase 2B

19 December 2026 · [Plan](../../production/plan.md) · [Transport](../transport.md) · [Matched frames](frames.md) · [Moving reflection](reflection.md)

The native path tracer and Blender Cycles were compared at **23 frozen poses across ten controlled scenes**. Every full-frame relative RGB L2 error was below 4%. The hardest view was the clear sphere. A longer, independently seeded test reduced its centre-view error from 3.93% to 2.83%. In motion the first reconstruction left a dark reflection behind a moving object. [The replay](reflection.md) measures the original failure, the correction and the remaining edge error separately.

These are optical instruments. Their dimensions, refractive indices, colours and leaf proportions are experimental choices. No material measured here establishes a period recipe or qualifies a production asset. Frozen views cannot establish stability while walking.

| Control and raw measurements | Square width | Phases | Full-frame relative L2 in phase order |
|---|---:|---|---|
| [Clear sphere](reports/glass-check.json) | 448 | 0, .5, 1 | 3.751%, 3.931%, 3.506% |
| [Right-angle prism](reports/prism-check.json) | 384 | 0 | 1.031% |
| [Absorbing slab](reports/slab-check.json) | 128 | 0, 1 | 0.653%, 0.660% |
| [Glass enclosing water](reports/stack-check.json) | 128 | 0, 1 | 0.672%, 0.683% |
| [GGX roughness ladder](reports/ggx-check.json) | 384 | 0, .5, 1 | 2.876%, 2.752%, 2.993% |
| [Grazing GGX](reports/grazing-check.json) | 128 | 0, .5, 1 | 0.974%, 0.762%, 0.796% |
| [White furnace](reports/furnace-check.json) | 128 | 0, .47, 1 | 0.434%, 0.508%, 0.516% |
| [Single leaf](reports/sheet-check.json) | 192 | 0, 1 | 0.606%, 0.615% |
| [Overlapping leaves](reports/leaf-check.json) | 320 | 0 | 0.149% |
| [Off-camera flag](reports/mirror-check.json) | 384 | 0, .5, 1 | 0.411%, 0.428%, 0.442% |

## Refraction and energy

| Native sphere at the first pose | Matched Cycles view |
|---|---|
| ![Glass in front of a striped ruler](captures/glass-n000.png) | ![Cycles ruler and floor caustic](captures/glass-p000.png) |

The camera moves 0.9 m past a closed, outward-facing sphere of radius 0.345 m. The broken horizontal registers and coloured bands distinguish inversion through the sphere from surface reflection. The white patch on the floor moves as projected by the camera. Both renderers trace the source through the glass, with specular caustics enabled. The standard for this control is the [smooth dielectric model](https://pbr-book.org/4ed/Reflection_Models/Dielectric_BSDF) with [unpolarised Fresnel and Snell refraction](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission).

- The sphere-only region is the analytic tangent cone through the pinhole. Its relative L2 errors were 4.87%, **5.03%** and 4.79%. The central silhouette has more error than the full frame. A 6% local regression check leaves room for path noise.
- The caustic region excludes the sphere, using normalised image columns .55–.97 and rows .675–.92 from the top. Weighted centroids of positive luminance over .22 differed by at most **0.048 pixel**. Region mean luminance differed by at most 0.027%. This checks placement and integral in one window. Fine structure elsewhere can still be wrong.
- The central repeat used native seed 90017 and Cycles seed 89. At 4096 samples, changing only the native seed changed the full frame by 4.66% L2. With that new seed, extending the cap from 16 to 24 native vertices changed it by 0.031%. Doubling to 8192 samples changed it by 2.33%. Changing both Cycles seed and sample count changed its image by 2.58%. The new cross-renderer pair measured 2.83% full frame, 3.62% inside the sphere and 0.0115 pixel centroid displacement. These comparisons indicate substantial sampling noise. They give no bound on shared bias.

### A critical angle with a known location

The right-angle prism turns the incident ray toward a unit source on the right. The glass-to-air critical angle is `asin(1/1.5) = 41.8103°`. Allowing for refraction at the front plane places the threshold at a camera ray angle of −4.788°, pixel-centre column 137.21. A 12 × 12 quadrature inside each pixel predicts the first column reaching .85 luminance at **138**. The native eight-row average also reached it at **138**. The mean absolute difference across the central profile was .00211, maximum .01074. The analytic profile multiplies entry transmission, sloping-face Fresnel reflection and exit transmission. Longer internal returns are present in the two renders and absent from that approximation.

### Attenuation and nested media

A 0.4 m planar slab uses linear extinction (.20, .72, .98) per metre. For per-interface intensity reflectance `R`, `b = exp(−σ × 0.4 / cos θglass)` and incoherent transmission `T = (1−R)² b / (1−(Rb)²)`. The 12 × 12 central average for the first view was (.85203, .69171, .62329), against (.85190, .69159, .62316). The largest relative channel error over both angles was **0.020%**. In Blender the volume absorption node receives one minus the coefficient at density one. See the [Cycles volume closure](https://github.com/blender/blender/blob/main/intern/cycles/kernel/svm/closure.h).

The clear stack crosses air → glass (1.5) → water (4/3) → glass → air. The water box is enclosed by glass. Cycles receives a relative index at the inner boundary. The native tracer receives both absolute indices. Incoherent returns in parallel lossless layers give `T = 1 / (1 + Σ Rᵢ/(1−Rᵢ))`. At the first angle the native patch was .91643 against .91720. Maximum relative error was **0.084%**. Both analytic layer tests use a narrow bundle aimed well inside the finite faces. These controls start in air and return to air. The squared-index factors cancel over a complete path. They cannot isolate a camera starting in a medium, overlapping solids, a rough dielectric interface or every internal reflection at a water boundary.

## Glossy response

| Native roughness ladder | Matched Cycles view |
|---|---|
| ![Four differently polished samples](captures/ggx-n050.png) | ![Cycles roughness ladder](captures/ggx-p050.png) |

The spheres mix 23% white single-scatter isotropic GGX with 77% Lambertian response. Roughness `r` maps to `α = r²` for these Blender closures. The model uses [Smith masking](https://pbr-book.org/4ed/Reflection_Models/Roughness_Using_Microfacet_Theory) and [visible normal sampling](https://jcgt.org/published/0007/04/01/). It does not model a measured conductor, angle-dependent coating Fresnel or compensation for multiple microfacet scattering.

The lower pair then upper pair read left to right. Each sphere is sampled inside a 0.223 m radius mask on a 0.225 m surface. Peak means the 99.7th luminance percentile. A footprint counts the pixels over the stated fraction from the median up to the peak.

| Roughness | Native peak at phase .5 | Quarter-height area | Half-height area |
|---|---:|---:|---:|
| .18 | 1.990 | 2.80% | 2.25% |
| .34 | 1.176 | 3.81% | 2.10% |
| .54 | .652 | 13.36% | 6.21% |
| .78 | .202 | 33.79% | 20.32% |

At all three angles peak decreased and quarter-height area increased. The half-height area narrowed slightly from .18 to .34 in both renderers. That measure depends on the finite source footprint, sphere position and the moving threshold. Keep both measures when checking changes. No paired measurement differed by more than 1.92% relative.

### Oblique control

A separate flat, white, roughness .8 surface sees one rectangular emitter. A 24 × 24 Gauss–Legendre area integral over the emitter averages the predicted response of the 12 × 12 central pixels. Smith height correlation uses `G₂ = GᵢGₒ / (Gᵢ + Gₒ − GᵢGₒ)`, as in the [Cycles microfacet evaluation](https://github.com/blender/blender/blob/main/intern/cycles/kernel/closure/bsdf_microfacet.h). The separable product column is a deliberate alternative calculation that exposes a large error near grazing incidence. Upstream source links describe the model. The local Blender build supplies the independent renders.

| View angle from normal | Separable product | Correlated prediction | Native mean |
|---:|---:|---:|---:|
| 82.22° | .11990 | .17267 | .17274 |
| 63.21° | .09221 | .10334 | .10339 |
| 48.87° | .06915 | .07268 | .07271 |

### Energy control

Five white GGX strips and a unit Lambertian strip share a plane under a 512 m square unit-radiance panel 1.2 m above it. This finite source omits a thin horizon band. Eight central rows, with boundary pixels removed, give 76–136 pixels per strip. An independent full-hemisphere integral uses the cumulative distribution of `D(h) cos θh` and the mean view cosine per strip. The table gives native patch luminance.

| Approximate view | Lambert | .18 | .34 | .54 | .78 | 1.0 |
|---|---:|---:|---:|---:|---:|---:|
| 82° | .9998 | .9673 | .8804 | .8674 | .8035 | .7088 |
| 44.5° | 1.0000 | .9982 | .9754 | .8546 | .6031 | .3749 |
| 0.7–1.8° | .9998 | .9989 | .9839 | .8862 | .5833 | .3077 |

No tested patch gained 1% over unit input. The maximum absolute native deviation from the ideal hemisphere was below .00196. Independent quadrature at 0°, 45°, 75° and 82° changed by at most .000472 when increasing order from 128 to 256 with twice as many azimuth nodes. The dark rough strips show the expected loss of energy in single scattering. A layered glaze or wet chalk study still needs its own calibration.

## Thin tissue and overlap

| One sheet from above | Same sheet from below | Opposite windings against grey |
|---|---|---|
| ![Reflection](captures/sheet-n000.png) | ![Transmission](captures/sheet-n100.png) | ![Two geometric blades](captures/leaf-n000.png) |

These idealised leaves have a solid triangular silhouette and no opacity texture. Each interaction uses linear tint (.28, .64, .11), with .66 weight on the incident side and .34 on the opposite side. Both lobes follow the [diffuse cosine law](https://pbr-book.org/4ed/Reflection_Models/Diffuse_Reflection). The projected shape is mirrored across the plane when the eye reverses. The centre green ratio was .51509 against .34/.66 = .51515. Maximum channel error against an area integral was .046%. The exactly edge-on native camera recorded zero peak radiance after 64 samples.

With the second leaf reversed and 8 cm behind the first, mean green for the near, far and overlapping patches was .08704, .09644 and .03086. Cycles gave .08701, .09647 and .03085. Interreflection and finite light angle affect these levels. The bright background dominates the full frame, so the script also compares all pixels where reference luminance is below .13. This leaf-only L2 was **1.84%**. This isolates tissue transport from [TreeGen coverage and maps](../elder/README.md). Veins, scattering anisotropy, leaf gloss and a calibrated species response remain separate work.

## Reproduction and boundaries

The [BlenderCLI builder](../../../tools/blender/optics.py) creates one experiment at a time in metres. It checks mesh intersections, validates orientation of closed media and verifies the sphere pole heights at intentional point contacts. [bench.py](../../../tools/blender/bench.py) exports the original version 1 layout. A part-index pass assigns `uv.z = −2` and `uv.w = IOR` for a dielectric, with RGB as extinction per metre. For untextured tissue, `uv.z = −1` and `uv.w` stores the transmission fraction. The [editable files](../../../fixtures/optics/) preserve the starting pose before the render loop. The CLI reported a sandboxed thumbnail-cache write failure. Saved Blender files reopened successfully.

The captured device was one GeForce RTX 5080, driver code 2584739840. Native Vulkan used validation, a 16-vertex limit, batch 4, seed 1, no preview filter and no tone mapping. BlenderCLI 5.4.0 Alpha used OptiX, seed 37, 16 bounces, no glossy blur, no denoise, no adaptive sampling, no radiance clamp and a unit box pixel filter. Both use a matched horizontal pinhole, a black world and one one-sided area source. The camera is stationary within each exposure. The sphere and furnace used 4096 paths per pixel, all other frozen views 2048. The repeat above is separate.

[The checker](../../../tools/check_optics.py) compares linear, finite, nonnegative float RGB using `‖native−Cycles‖₂ / ‖Cycles‖₂`. PNG is for inspection with exposure zero and clipped display highlights. PFM and EXR stay in the working directory. Each report includes SHA-256 of the exported binary and reference PFM. The native capture executable measured here had SHA-256 `d40e5b9792c3720552fd8ce258880edf3345768e704facbfac493c62814c99a8`. The 5% full-frame guard and scene-specific checks in the script detect regressions under these settings. A successful run changes no approval.

Run at the repository root with Python 3.12 and NumPy. Use an empty output directory for a fresh run. Select any case from the first table by its linked report filename without `-check.json`. The final command runs the longer glass study.

~~~powershell
cargo build --release --locked
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
$exe = Join-Path $target 'release/englandrpg.exe'
$blender = 'D:\BlenderCLR\install\blender.exe'
python tools/check_optics.py mirror --blender $blender --exe $exe --out out/optics
python tools/check_optics.py glass --repeat --blender $blender --exe $exe --out out/optics
~~~

Omit `--blender` to reuse the Cycles captures, or omit `--exe` to reuse the native captures. Omitting both runs analysis only. The script compares regenerated scene JSON and binary geometry with the checked fixtures. Inspect an export difference before updating references. For CPU Cycles use the builder directly, for example `& $blender tools/blender/optics.py mirror --out out/optics --cpu --size 384 --samples 2048 --phases 0 .5 1`, followed by the checker with `--exe` only.
