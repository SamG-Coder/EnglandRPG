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
