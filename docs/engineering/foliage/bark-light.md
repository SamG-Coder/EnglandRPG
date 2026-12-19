# The brightness of a tilted surface

**Phase 2B · CPU control.** A leaf seen almost edge-on can look too bright for two different reasons. A camera sample may see the lamp through a [gap](../motion/display.md). A surface may also return more power than it receives. Here the camera and light stay attached to a single surface point. This isolates the second problem. Run this alongside the [two-sided slope check](../transport-audit.md).

At a fixed point, exchange a small source and a small detector. Divide the measured signal by their two projected areas. A reciprocal model gives the same result in both directions. Also hold one direction fixed and collect the light over all outgoing directions. A white surface should return at most the arriving flux. Passing only a white illumination test at the eye can miss large errors at the light.

## The two faces

The basis for this experiment is the projected pair of faces and the diffuse radiosity calculation in Schüßler, Heitz, Hanika and Dachsbacher, [Microfacet-based Normal Mapping for Robust Monte Carlo Path Tracing](https://jo.dreggn.org/home/2017_normalmap.pdf#page=4), ``4 and 6.1. The model below uses white interreflections, a single application of the pigment, a symmetric taper and a separate geometric glossy lobe. These are choices for the V01 lighting test. They do not establish the true optical properties of elder.

Take a unit triangle normal `g` and mapped direction `n` in its upper hemisphere. Set `c = dot(n,g)`, `a = c g − n`, `s = length(a)`. A unit of projected surface has tilted area `1/c` and upright area `s/c`. The second face points along `a`. For a direction `w` pointing away from the surface, `z = dot(g,w) > 0`. The projected fraction seeing the upright face is

~~~text
q(w) = clamp(dot(a,w) / (cz), 0, 1)
h = s / (1+c)
M = h / (1+h)
~~~

The cosine-weighted mean of `q` is `M`. Integrate `cz q = max(0,a·w) − max(0,−n·w)` over the upper hemisphere to obtain `M = (s+c−1)/(2c)`. The expression in `h` avoids cancellation on shallow slopes. At zero tilt use the flat limit.

The fractions of diffuse energy returning from the tilted and upright faces to their neighbours are `P = (1+s−c)/2` and `U = (1+h)/2` respectively. Their area-weighted returns match. For incoming and outgoing fractions `i` and `o`, the diffuse response relative to Lambert is

~~~text
D = [c(1−i)(1−o) + (c/s)io + cU((1−i)o + i(1−o))] / (1−PU)
  = 1 + L(i−M)(o−M)/M
L = (1−h²)/(2+h+h²)
~~~

That form makes the unit mean and symmetry visible. It also exposes a problem. Near the horizon a small rotation can sweep across both clipping boundaries, especially on a shallow tilt.

## Keeping motion bounded

Set `δ = 0.16` and `b(z) = smoothstep(0,δ,z)`. Use the same taper at both ends. Clipping the modulation can slightly increase its integral, so include a conservative normalizer.

~~~text
C  = min(M, 0.30 δ² (0.5−M))
D' = [1 + L b(zi) b(zo) (i−M)(o−M) / max(M,10⁻⁶)] / (1 + LC)
~~~

Under the geometric cosine measure, the azimuthal mean of `q` decreases with `z` and cannot exceed one half. The covariance of `1−b` with `q` is therefore nonnegative. Its upper bound is the smaller of `M` and `(0.5−M)∫₀^δ 2z(1−b) dz`. This is `C`. Holding one end fixed, the largest possible positive change in the numerator's mean is `LC`. The denominator covers it at the cost of a small attenuation. The epsilon only reduces contrast.

Sample the diffuse part with the geometric cosine. For a thin leaf, fold a direction from the opposite side by negating the **whole vector**. Use 0.26 of the matte share in transmission and 0.74 in reflection. Swapping sides reverses the mapped and geometric normals together. Gloss uses the triangle normal, stays on the incident side and uses a visible GGX normal. Count a reflected ray below the surface as a zero contribution. Retrying only successful samples raises the estimate.

## Repeat the independent check

~~~powershell
python -B tools/check_bark_furnace.py --order 96
python -B tools/test_bark_furnace.py
python -B tools/test_folded_sheet.py
~~~

[The integrator](../../../tools/check_bark_furnace.py) partitions a projected disk into chords, splitting at both clipping boundaries. It measures the escape fraction on each face directly and sums successive returns until the remaining weight is below 10⁻¹⁴. A second integral checks the probability of a rejected glossy sample. [Deliberate errors](../../../tools/test_bark_furnace.py) exercise the pigment, symmetry, density, null events, normalizer and angular guard. [Sheet checks](../../../tools/test_folded_sheet.py) exchange the two sides and integrate reflection and transmission together.

| Largest observed value, 147 slope, view and roughness combinations | Order 32 | Order 96 |
|---|---:|---:|
| Direction pairs tested | 1,201,268 | 6,997,364 |
| Integrated white response including gloss | 0.999571 | 0.999567 |
| Absolute difference from explicit diffuse returns | 2.76 × 10⁻¹⁴ | 2.78 × 10⁻¹⁴ |
| Absolute projected reciprocity residual | 5.56 × 10⁻¹⁷ | 8.33 × 10⁻¹⁷ |
| Gloss density integral error including rejected events | 0.0000248 | 0.0000052 |
| One-degree change in angular diffuse distribution, L1 | 8.398% | 8.394% |

The one-degree check measures integrated absolute angular change over this sample set. Individual highlights can move further. These CPU results alone do not certify compiled shaders, tree visibility, or the appearance of the [front-lit walk](native-front.md).

## Test the finite light on the GPU

The [Vulkan plane tests](../grain/response.md) use `groove_v1` on textured bark and leaves. The 126 tree cases cover transmitted and reflected light, a change of sign in the view direction along the tilt and three mapped normals. They exercise single light sampling and the mixed estimator against independent numerical integrals. The full tree also needs the visibility, deformation and motion checks below.

## Match a native tree frame

Use the two 192 × 108 routes in the [crown](README.md) and [front lighting](front.md) studies with one temporal sample, validation enabled, seed 1 and no warmup. The first pose must have zero wind. Point the checker at each analysis directory. These examples assume the recording names below.

~~~powershell
python -B tools/test_tree_guides.py
python -B tools/check_tree_guides.py out/sheet/front/live
python -B tools/check_tree_guides.py out/sheet/crown/live
~~~

[The checker](../../../tools/check_tree_guides.py) casts the recorded primary rays again on the CPU, looks up the leaf and bark normal maps with their different boundary rules and compares predictions with the recorded normals. It also turns the view half a degree in each direction at the same hit. The two predictions can be nearly identical. To distinguish them, check where they differ by more than 0.10 in unit-vector distance. The reported response must be the closer one on at least 95% of those hits. There must be at least one such hit per material. Check the absolute error as well. The repeated high-frequency bark map magnifies small differences in barycentric coordinates. Its tolerance is wider and the output includes its full error percentiles.

On the original paired-lift films, all 11,848 and 16,888 leaf ranges and all 1,116 and 669 bark ranges agreed within 0.1 mm at the front and crown respectively. The old response was closer on all 171 distinguishable leaf hits and 230 distinguishable bark hits. This is a control for detecting the earlier normal convention.

Pass `--control` with an older recording to verify that changing only tree shading preserved hit IDs, material parameters, motion vectors, primary ranges and all other normals. Use `--guides-only` with that option for a placed tree. Compare two films of the same room material version. A path can see the tree after hitting the room, so the check permits the resulting radiance to change.
